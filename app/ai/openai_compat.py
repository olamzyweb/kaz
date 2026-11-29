"""OpenAI-compatible chat provider (OpenCode Zen, and any /chat/completions endpoint).

Sends tools natively and returns tool calls in the shape the rest of KAZ already uses:
    [{"tool": "<name>", "arguments": {...}}]
"""
from __future__ import annotations

import json
from typing import Any, AsyncIterator, Dict, List, Optional

import httpx

from .provider import AIProvider, AIResponse


def to_openai_tools(tools: Optional[List[Dict[str, Any]]]) -> list[dict]:
    """KAZ tool schemas ({name, description, parameters, permission}) -> OpenAI function tools."""
    out = []
    for t in tools or []:
        out.append({
            "type": "function",
            "function": {
                "name": t["name"],
                "description": t.get("description", ""),
                "parameters": t.get("parameters") or {"type": "object", "properties": {}},
            },
        })
    return out


class OpenAICompatProvider(AIProvider):
    def __init__(self, base_url: str, api_key: str, timeout: float = 60.0, via_hosts: Optional[List[str]] = None, name: str = ""):
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.name = name or self.base_url
        self.via_hosts = via_hosts or []   # see app/ai/netfallback.py
        self.client = httpx.AsyncClient(timeout=httpx.Timeout(connect=5.0, read=timeout, write=30.0, pool=10.0))

    async def _request(self, method: str, path: str, **kwargs) -> httpx.Response:
        from app.ai.netfallback import request_with_fallback
        return await request_with_fallback(self.client, method, f"{self.base_url}{path}", self.via_hosts, **kwargs)

    def _headers(self) -> dict:
        return {"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"}

    async def chat(
        self,
        messages: List[Dict[str, Any]],
        model: str,
        tools: Optional[List[Dict[str, Any]]] = None,
        temperature: float = 0.3,
        max_tokens: int = 512,
    ) -> AIResponse:
        payload: Dict[str, Any] = {
            "model": model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
            "stream": False,
        }
        oa_tools = to_openai_tools(tools)
        if oa_tools:
            payload["tools"] = oa_tools
            payload["tool_choice"] = "auto"

        resp = await self._request("POST", "/chat/completions", headers=self._headers(), json=payload)
        if resp.status_code >= 400:
            raise RuntimeError(f"{model}: HTTP {resp.status_code} {resp.text[:300]}")
        data = resp.json()
        msg = (data.get("choices") or [{}])[0].get("message") or {}

        tool_calls = []
        for tc in msg.get("tool_calls") or []:
            fn = tc.get("function") or {}
            raw_args = fn.get("arguments") or "{}"
            try:
                args = json.loads(raw_args) if isinstance(raw_args, str) else dict(raw_args)
            except json.JSONDecodeError:
                args = {}
            tool_calls.append({"tool": fn.get("name"), "arguments": args, "id": tc.get("id")})

        return AIResponse(text=(msg.get("content") or "").strip(), tool_calls=tool_calls, raw=data)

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
        messages: List[Dict[str, Any]] = []
        if system:
            messages.append({"role": "system", "content": system})
        if images:
            content: list = [{"type": "text", "text": prompt}]
            content += [{"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{b64}"}} for b64 in images]
            messages.append({"role": "user", "content": content})
        else:
            messages.append({"role": "user", "content": prompt})
        return await self.chat(messages, model or "big-pickle", tools, temperature, min(max_tokens, 512))

    async def stream(self, prompt: str, images=None, system=None, tools=None, model=None, temperature: float = 0.3, **kwargs) -> AsyncIterator[str]:
        # Non-streaming for now; one chunk keeps the interface honest until the voice pipeline streams.
        resp = await self.generate(prompt, system=system, tools=tools, model=model, temperature=temperature)
        yield resp.text

    async def generate_structured(self, prompt: str, schema: Any, system=None, model=None, **kwargs) -> Any:
        resp = await self.generate(prompt, system=system, model=model, **kwargs)
        try:
            data = json.loads(resp.text)
            return schema.model_validate(data) if hasattr(schema, "model_validate") else data
        except Exception:
            return resp.text

    async def list_models(self) -> List[str]:
        r = await self._request("GET", "/models", headers=self._headers())
        r.raise_for_status()
        return [m["id"] for m in r.json().get("data", [])]

    async def close(self):
        await self.client.aclose()
