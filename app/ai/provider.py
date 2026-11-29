"""Abstract AI provider.

All model backends implement AIProvider.
"""
from __future__ import annotations
from abc import ABC, abstractmethod
from typing import AsyncIterator, Any, Dict, List, Optional
from pydantic import BaseModel

class AIResponse(BaseModel):
    text: str
    tool_calls: List[Dict[str, Any]] = []
    raw: Dict[str, Any] = {}

class AIProvider(ABC):
    @abstractmethod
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
        ...

    @abstractmethod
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
        ...

    @abstractmethod
    async def generate_structured(
        self,
        prompt: str,
        schema: Any,
        system: Optional[str] = None,
        model: Optional[str] = None,
        **kwargs,
    ) -> Any:
        ...

    async def health(self) -> bool:
        try:
            await self.generate("ping", max_tokens=5)
            return True
        except Exception:
            return False
