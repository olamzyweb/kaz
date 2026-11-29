"""Ollama provider for local models."""
from __future__ import annotations

import json
import base64
from typing import AsyncIterator, Any, Dict, List, Optional
import httpx
from .provider import AIProvider, AIResponse

class OllamaProvider(AIProvider):
    def __init__(self, host: str = "http://127.0.0.1:11434", timeout: Optional[float] = None):
        self.host = host.rstrip("/")
        from app.core.config import get_config
        self.num_threads = get_config().get("ai.local_threads", 6)  # was hard-coded to 2 on an 8-thread CPU
        self.timeout = timeout
        if self.timeout is None:
            self.client = httpx.AsyncClient(timeout=None)
        else:
            self.client = httpx.AsyncClient(timeout=httpx.Timeout(connect=60.0, read=self.timeout, write=120.0, pool=60.0))

    async def generate(
        self,
        prompt: str,
        images: Optional[List[str]] = None,
        system: Optional[str] = None,
        tools: Optional[List[Dict[str, Any]]] = None,
        model: Optional[str] = None,
        temperature: float = 0.3,
        max_tokens: int = 2048,
        **kwargs,
    ) -> AIResponse:
        model = model or "gemma3:4b"

        system_prompt = system or ""

        import os
        num_predict = 350 if max_tokens == 2048 else max_tokens

        payload: Dict[str, Any] = {
            "model": model,
            "prompt": prompt,
            "stream": False,
            "options": {
                "temperature": temperature,
                "num_predict": num_predict,
                "num_ctx": 4096,
                "num_thread": self.num_threads,
                "stop": ["\nUser:", "\nUSER:", "\nUSER (TMB):", "\nUser (TMB):", "\nTMB:", "\nKAZ AI:", "\nKAZ:"]
            },
        }
        if system_prompt:
            payload["system"] = system_prompt
        if images:
            payload["images"] = images

        try:
            resp = await self.client.post(f"{self.host}/api/generate", json=payload)
            resp.raise_for_status()
            data = resp.json()
            text = data.get("response", "")
            tool_calls = []
            if tools and text:
                import re
                cleaned = text.strip()
                if cleaned.startswith("```"):
                    cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned, flags=re.IGNORECASE)
                    cleaned = re.sub(r"\s*```$", "", cleaned)
                json_match = re.search(r"\{.*\}", cleaned, re.DOTALL)
                if json_match:
                    try:
                        parsed = json.loads(json_match.group(0))
                        if isinstance(parsed, dict) and ("tool" in parsed or "name" in parsed):
                            if "name" in parsed and "tool" not in parsed:
                                parsed["tool"] = parsed["name"]
                            tool_calls = [parsed]
                    except Exception:
                        pass
            return AIResponse(text=text, tool_calls=tool_calls, raw=data)
        except httpx.ConnectError as e:
            raise ConnectionError(
                f"Cannot connect to Ollama at {self.host}. Is 'ollama serve' running? ({e})"
            ) from e

    async def stream(
        self,
        prompt: str,
        images: Optional[List[str]] = None,
        system: Optional[str] = None,
        tools: Optional[List[Dict[str, Any]]] = None,
        model: Optional[str] = None,
        temperature: float = 0.3,
        **kwargs,
    ) -> AsyncIterator[str]:
        model = model or "gemma3:4b"
        payload: Dict[str, Any] = {
            "model": model,
            "prompt": prompt,
            "stream": True,
            "options": {"temperature": temperature},
        }
        if system:
            payload["system"] = system
        if images:
            payload["images"] = images

        async with self.client.stream("POST", f"{self.host}/api/generate", json=payload) as resp:
            resp.raise_for_status()
            async for line in resp.aiter_lines():
                if not line:
                    continue
                try:
                    data = json.loads(line)
                    chunk = data.get("response", "")
                    if chunk:
                        yield chunk
                    if data.get("done"):
                        break
                except json.JSONDecodeError:
                    continue

    async def generate_structured(
        self,
        prompt: str,
        schema: Any,
        system: Optional[str] = None,
        model: Optional[str] = None,
        **kwargs,
    ) -> Any:
        # Leverage Ollama format=json if schema provided
        resp = await self.generate(prompt, system=system, model=model, **kwargs)
        # Try to validate with pydantic
        try:
            import json as _json
            data = _json.loads(resp.text)
            if hasattr(schema, "model_validate"):
                return schema.model_validate(data)
            return data
        except Exception:
            return resp.text

    async def list_models(self) -> List[str]:
        try:
            r = await self.client.get(f"{self.host}/api/tags")
            r.raise_for_status()
            return [m["name"] for m in r.json().get("models", [])]
        except Exception:
            return []

    async def close(self):
        await self.client.aclose()
