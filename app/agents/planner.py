"""Planner."""
from __future__ import annotations
from app.ai.router import get_router
from app.ai.prompts import SYSTEM_RESEARCH

class Planner:
    async def plan(self, goal: str) -> str:
        router = get_router()
        try:
            resp = await router.generate_reasoning(
                prompt=f"Goal: {goal}\nProduce a step plan using available tools.",
                system=SYSTEM_RESEARCH,
            )
            return resp.text
        except Exception as e:
            return f"[Planner error: {e}]"
