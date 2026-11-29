"""Executor."""
from __future__ import annotations
import logging
from app.agents.base import Agent, AgentConfig

logger = logging.getLogger("kaz-ai.executor")

class Executor(Agent):
    async def execute_plan(self, plan: str):
        logger.info(f"Executing plan: {plan[:200]}")
        return await self.run()
