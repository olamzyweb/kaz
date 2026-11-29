"""Model router: Groq (fast, simple), OpenRouter (general), Gemini (vision + research), local Ollama as the last resort.

Each request has a tier. The config lists, per tier, an ordered chain of "provider:model" entries; the router walks the
chain and moves on when a provider is missing, cooling down (quota/rate limit), failing, or returns an empty reply.
"""
from __future__ import annotations
import logging
import os
import re
import time
from typing import Optional
from app.core.config import get_config
from app.ai.ollama import OllamaProvider
from app.ai.provider import AIProvider, AIResponse

logger = logging.getLogger("kaz-ai.router")

_COMPLEX = ("explain", "why ", "how does", "how do ", "how would", "compare", "difference", "write ", "draft", "summarize",
            "summarise", "plan ", "research", "analyze", "analyse", "describe", "story", "essay", "teach", "advice",
            "should i", "recommend", "pros and cons", "translate", "rewrite", "what do you think")

def classify_tier(text: str) -> str:
    """'simple' = short commands/chit-chat (fast Groq); 'general' = anything that needs more thought."""
    t = " " + text.lower().strip() + " "
    if len(t.split()) <= 12 and not any(w in t for w in _COMPLEX):
        return "simple"
    return "general"

def _cooldown_for(error: str) -> float:
    """Seconds to leave a provider alone after this error."""
    e = error.lower()
    if "per-day" in e or "daily" in e or "resource_exhausted" in e or "quota" in e:
        return 1800.0
    if "429" in e or "rate limit" in e or "per-min" in e:
        return 60.0
    if "401" in e or "403" in e or "invalid api key" in e:
        return 3600.0
    return 20.0

class AIRouter:
    def __init__(self, providers: Optional[dict] = None, routing: Optional[dict] = None):
        cfg = get_config()
        self.config = cfg
        self.ollama = OllamaProvider(host=cfg.ai_host, timeout=cfg.get("ai.timeout", 60))
        self.providers: dict = providers if providers is not None else self._build_providers(cfg)
        self.routing: dict = routing if routing is not None else (cfg.get("ai.routing") or {})
        self._down_until: dict[str, float] = {}
        self.remote = next(iter(self.providers.values()), None)   # truthy when any cloud provider exists (legacy callers)

    # ---- setup ----
    @staticmethod
    def _build_providers(cfg) -> dict:
        if not cfg.get("privacy.cloud_ai", False):
            logger.warning("privacy.cloud_ai is false: using local Ollama only")
            return {}
        from app.ai.openai_compat import OpenAICompatProvider
        out = {}
        for name, spec in (cfg.get("ai.providers") or {}).items():
            key = os.getenv(spec.get("key_env", ""))
            if not key:
                logger.info(f"provider {name}: no {spec.get('key_env')} in .env, skipping")
                continue
            out[name] = OpenAICompatProvider(spec["base_url"], key, timeout=spec.get("timeout", 25),
                                             via_hosts=spec.get("via_hosts") or [], name=name)
        return out

    def status(self) -> dict:
        now = time.monotonic()
        return {n: ("cooling down" if self._down_until.get(n, 0) > now else "ready") for n in self.providers}

    # ---- chain walking ----
    def _chain(self, tier: str) -> list[tuple[str, str]]:
        out = []
        for entry in self.routing.get(tier) or []:
            prov, _, model = str(entry).partition(":")
            if prov and model:
                out.append((prov, model))
        return out

    def _available(self, prov: str) -> bool:
        return prov in self.providers and time.monotonic() >= self._down_until.get(prov, 0.0)

    def _mark_down(self, prov: str, error: str) -> None:
        secs = _cooldown_for(error)
        self._down_until[prov] = time.monotonic() + secs
        logger.warning(f"{prov} cooling down for {int(secs)}s: {error[:120]}")

    async def _walk(self, tier: str, prompt: str, **kwargs) -> Optional[AIResponse]:
        for prov, model in self._chain(tier):
            if not self._available(prov):
                continue
            try:
                resp = await self.providers[prov].generate(prompt, model=model, **kwargs)
            except Exception as e:
                logger.warning(f"{prov}:{model} failed: {str(e)[:140]}")
                self._mark_down(prov, str(e))
                continue
            if resp.text or resp.tool_calls:
                logger.info(f"answered by {prov}:{model} (tier {tier})")
                return resp
            logger.warning(f"{prov}:{model} returned an empty reply")
        return None

    async def _run(self, kind: str, prompt: str, tier: str = "general", **kwargs) -> AIResponse:
        if kind != "vision" and self.providers:
            resp = await self._walk(tier, prompt, **kwargs)
            if resp:
                return resp
            logger.warning("all cloud providers unavailable; falling back to local Ollama")
        # Local fallback (also the only path for vision-kind calls with images that must stay on this PC)
        local_model = (self.config.model_config(kind) or {}).get("name") or "gemma3:4b"
        return await self.ollama.generate(prompt, model=local_model, **kwargs)

    # ---- public API (kept compatible with the old router) ----
    async def generate_fast(self, prompt: str, tier: str = "general", **kwargs):
        return await self._run("action", prompt, tier=tier, **kwargs)

    async def generate_reasoning(self, prompt: str, images=None, tier: str = "general", **kwargs):
        return await self._run("reasoning", prompt, tier=tier, images=images, **kwargs)

    async def generate_vision(self, prompt: str, images=None, **kwargs):
        return await self._run("vision", prompt, images=images, **kwargs)

    async def cloud_vision(self, prompt: str, b64_jpeg: str) -> str:
        """Read an image with the vision chain (Gemini first). Raises RuntimeError if no cloud vision model answers."""
        errors = []
        for prov, model in self._chain("vision"):
            if not self._available(prov):
                continue
            try:
                resp = await self.providers[prov].generate(prompt, images=[b64_jpeg], model=model, max_tokens=400)
                if resp.text:
                    logger.info(f"vision answered by {prov}:{model}")
                    return resp.text.strip()
                errors.append(f"{prov}: empty reply")
            except Exception as e:
                errors.append(f"{prov}: {str(e)[:80]}")
                self._mark_down(prov, str(e))
        raise RuntimeError("; ".join(errors) or "no cloud vision provider is configured")

    # ---- Gemini Google-Search grounding (research) ----
    async def grounded_answer(self, question: str) -> Optional[str]:
        """Answer using Google Search through Gemini, or None if unavailable (not billed, offline, disabled)."""
        gem = self.providers.get("gemini")
        if not gem or not self.config.get("ai.gemini_grounding", True) or not self._available("gemini_grounding"):
            return None
        model = self.config.get("ai.gemini_grounding_model", "gemini-3.5-flash-lite")
        try:
            from app.ai.netfallback import request_with_fallback
            r = await request_with_fallback(
                gem.client, "POST", f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent", gem.via_hosts,
                headers={"x-goog-api-key": gem.api_key, "Content-Type": "application/json"},
                json={"contents": [{"role": "user", "parts": [{"text": question + "\n\nAnswer in two or three short spoken sentences, plain text."}]}],
                      "tools": [{"google_search": {}}]})
            if r.status_code != 200:
                self._down_until["gemini_grounding"] = time.monotonic() + (3600 if r.status_code == 429 else 120)
                return None
            cand = (r.json().get("candidates") or [{}])[0]
            text = "".join(p.get("text", "") for p in cand.get("content", {}).get("parts", [])).strip()
            return text or None
        except Exception as e:
            logger.warning(f"grounded search failed: {str(e)[:100]}")
            self._down_until["gemini_grounding"] = time.monotonic() + 120
            return None

_router: AIRouter | None = None

def get_router() -> AIRouter:
    global _router
    if _router is None:
        _router = AIRouter()
    return _router
