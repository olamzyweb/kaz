"""Base agent with safety rails via ToolRegistry."""
from __future__ import annotations
import asyncio
import logging
from dataclasses import dataclass
from typing import Any, Dict, List
from app.tools.registry import get_registry

logger = logging.getLogger("kaz-ai.agent")

@dataclass
class AgentConfig:
    max_steps: int = 12
    max_time: int = 180  # seconds
    require_confirmation: bool = True

class Agent:
    def __init__(self, goal: str, config: AgentConfig | None = None):
        self.goal = goal
        self.config = config or AgentConfig()
        self.steps: List[Dict[str, Any]] = []
        self.registry = get_registry()

    async def run(self) -> Dict[str, Any]:
        from app.ai.router import get_router
        logger.info(f"Agent start: {self.goal}")
        router = get_router()
        start = asyncio.get_event_loop().time()

        for i in range(self.config.max_steps):
            elapsed = asyncio.get_event_loop().time() - start
            if elapsed > self.config.max_time:
                return {"ok": False, "error": f"Agent timed out after {elapsed:.1f}s", "steps": self.steps}

            step_num = i + 1
            # Generate plan / tool selection
            prompt = f"Goal: {self.goal}\nCompleted steps: {self.steps}\nSelect next tool or provide final answer."
            try:
                resp = await router.generate_fast(prompt, tools=self.registry.all_schemas())
                if resp.tool_calls:
                    tool_call = resp.tool_calls[0]
                    name = tool_call.get("tool") or tool_call.get("name")
                    args = tool_call.get("arguments", {})
                    res = await self.registry.call(name, args, require_confirmation=self.config.require_confirmation)
                    self.steps.append({"step": step_num, "action": name, "arguments": args, "result": res})
                else:
                    self.steps.append({"step": step_num, "thought": resp.text})
                    break
            except Exception as e:
                self.steps.append({"step": step_num, "error": str(e)})
                break

        return {"ok": True, "goal": self.goal, "steps": self.steps}
