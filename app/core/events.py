"""Simple event bus for assistant lifecycle."""
from __future__ import annotations
import asyncio
from typing import Callable, Dict, List

class EventBus:
    def __init__(self):
        self._subs: Dict[str, List[Callable]] = {}

    def on(self, event: str, handler: Callable):
        self._subs.setdefault(event, []).append(handler)

    def off(self, event: str, handler: Callable):
        if event in self._subs:
            self._subs[event] = [h for h in self._subs[event] if h != handler]

    async def emit(self, event: str, *args, **kwargs):
        for handler in self._subs.get(event, []):
            if asyncio.iscoroutinefunction(handler):
                await handler(*args, **kwargs)
            else:
                handler(*args, **kwargs)

bus = EventBus()
