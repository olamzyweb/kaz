"""Multi-step agent workflow runner with ToolRegistry safety enforcement."""
from __future__ import annotations

import inspect
import json
import logging
import re
from typing import Any, Callable, Dict, List, Optional

from app.tools.registry import ToolRegistry, get_registry

logger = logging.getLogger("kaz-ai.workflow")

MAX_WORKFLOW_STEPS = 4


def _strip_code_fences(text: str) -> str:
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned, flags=re.IGNORECASE)
        cleaned = re.sub(r"\s*```$", "", cleaned)
    return cleaned.strip()


def _parse_plan(raw: Any, max_steps: int = MAX_WORKFLOW_STEPS) -> List[Dict[str, Any]]:
    """Parse a 1-4 step JSON plan into normalized [{"tool": ..., "arguments": {...}}] items."""
    data = raw
    if isinstance(raw, str):
        cleaned = _strip_code_fences(raw)
        if not cleaned:
            return []
        try:
            data = json.loads(cleaned)
        except json.JSONDecodeError:
            match = re.search(r"\[.*\]|\{.*\}", cleaned, re.DOTALL)
            if not match:
                return []
            try:
                data = json.loads(match.group(0))
            except json.JSONDecodeError:
                return []

    if isinstance(data, dict):
        data = [data]
    if not isinstance(data, list):
        return []

    steps: List[Dict[str, Any]] = []
    for item in data:
        if not isinstance(item, dict):
            continue
        name = item.get("tool") or item.get("name")
        if not isinstance(name, str) or not name.strip():
            continue
        args = item.get("arguments")
        if args is None:
            args = item.get("args")
        steps.append({
            "tool": name.strip(),
            "arguments": args if isinstance(args, dict) else {},
        })
        if len(steps) >= max_steps:
            break
    return steps


def _clean_speech_fragment(text: str) -> str:
    return re.sub(r"\s+", " ", str(text)).strip().rstrip(".")


class MultiStepRunner:
    """Plans and executes 1 to 4 tool steps through ToolRegistry.call()."""

    def __init__(
        self,
        registry: Optional[ToolRegistry] = None,
        router: Any = None,
        planner: Optional[Callable[[str, List[Dict[str, Any]]], Any]] = None,
        max_steps: int = MAX_WORKFLOW_STEPS,
    ):
        self.registry = registry or get_registry()
        self.router = router
        self.planner = planner
        self.max_steps = max(1, min(int(max_steps), MAX_WORKFLOW_STEPS))

    async def plan(self, goal: str) -> List[Dict[str, Any]]:
        """Produce a 1 to 4 step plan for the given user goal."""
        schemas = [
            {
                "name": s["name"],
                "description": s["description"],
                "parameters": s["parameters"],
            }
            for s in self.registry.all_schemas()
        ]

        if self.planner is not None:
            raw = self.planner(goal, schemas)
            if inspect.isawaitable(raw):
                raw = await raw
            return _parse_plan(raw, max_steps=self.max_steps)

        router = self.router
        if router is None:
            from app.ai.router import get_router
            router = get_router()

        tools_summary = json.dumps(schemas, ensure_ascii=True)
        prompt = (
            f"Goal: {goal}\n"
            f"Available tools: {tools_summary}\n"
            f"Return a JSON array of 1 to {self.max_steps} steps in the exact format "
            f'[{{"tool": "<tool_name>", "arguments": {{...}}}}]. '
            "Return only valid JSON."
        )
        resp = await router.generate_fast(
            prompt,
            system="You are a concise task planner. Output only a JSON array of 1 to 4 tool steps.",
        )
        if getattr(resp, "tool_calls", None):
            return _parse_plan(resp.tool_calls, max_steps=self.max_steps)
        return _parse_plan(getattr(resp, "text", ""), max_steps=self.max_steps)

    async def run(self, goal: str) -> Dict[str, Any]:
        """Plan and execute steps sequentially, stopping on confirmation or failure."""
        logger.info(f"MultiStepRunner start: {goal}")
        try:
            plan_steps = await self.plan(goal)
        except Exception as e:
            logger.exception("MultiStepRunner planning failed")
            return {
                "ok": False,
                "goal": goal,
                "steps": [],
                "needs_confirmation": False,
                "error": f"Planning failed: {e}",
                "summary": f"I could not plan that request: {e}",
            }

        if not plan_steps:
            return {
                "ok": False,
                "goal": goal,
                "steps": [],
                "needs_confirmation": False,
                "error": "No valid steps planned.",
                "summary": "I could not find any valid steps for that request.",
            }

        executed: List[Dict[str, Any]] = []
        for idx, step in enumerate(plan_steps[: self.max_steps], start=1):
            tool_name = step["tool"]
            args = step.get("arguments", {})
            res = await self.registry.call(tool_name, args)
            executed.append({
                "step": idx,
                "tool": tool_name,
                "arguments": args,
                "result": res,
            })

            if res.get("needs_confirmation"):
                return {
                    "ok": False,
                    "goal": goal,
                    "steps": executed,
                    "needs_confirmation": True,
                    "pending_confirmation": res,
                    "summary": self._summarize(
                        executed,
                        stopped_reason="confirmation",
                        pending=res,
                    ),
                }

            if not res.get("ok"):
                return {
                    "ok": False,
                    "goal": goal,
                    "steps": executed,
                    "needs_confirmation": False,
                    "error": res.get("error", f"Step {idx} ({tool_name}) failed."),
                    "summary": self._summarize(
                        executed,
                        stopped_reason="error",
                        error=res.get("error", "Unknown error"),
                    ),
                }

        return {
            "ok": True,
            "goal": goal,
            "steps": executed,
            "needs_confirmation": False,
            "summary": self._summarize(executed),
        }

    @staticmethod
    def _summarize(
        executed: List[Dict[str, Any]],
        stopped_reason: Optional[str] = None,
        pending: Optional[Dict[str, Any]] = None,
        error: Optional[str] = None,
    ) -> str:
        """Build a clean, speech-ready summary of executed steps."""
        completed_parts: List[str] = []
        for entry in executed:
            res = entry["result"]
            if res.get("ok"):
                msg = res.get("result")
                if msg:
                    completed_parts.append(_clean_speech_fragment(msg))
                else:
                    completed_parts.append(f"Completed {entry['tool']}")

        parts: List[str] = []
        if completed_parts:
            parts.append(". ".join(completed_parts) + ".")

        if stopped_reason == "confirmation" and pending:
            tool = pending.get("tool", "this action")
            parts.append(f"Please confirm if you want me to run {tool}.")
        elif stopped_reason == "error":
            last_tool = executed[-1]["tool"] if executed else "workflow"
            err_text = _clean_speech_fragment(error or "Step failed")
            parts.append(f"Stopped at {last_tool}: {err_text}.")

        return " ".join(parts).strip()
