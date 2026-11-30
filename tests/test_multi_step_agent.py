import json
from types import SimpleNamespace

import pytest
from pydantic import BaseModel

from app.agents.workflow import MultiStepRunner
from app.core.permissions import PermissionLevel
from app.tools.registry import ToolDefinition, ToolRegistry


class TextArgs(BaseModel):
    text: str = ""


class CalcArgs(BaseModel):
    expr: str


def _make_registry(log: list[str]) -> ToolRegistry:
    reg = ToolRegistry()

    async def set_clip(args: TextArgs):
        log.append(f"set_clipboard:{args.text}")
        return True, f"Copied {args.text} to clipboard"

    async def calc(args: CalcArgs):
        log.append(f"calculate:{args.expr}")
        return True, "42"

    async def notify(args: TextArgs):
        log.append(f"notify:{args.text}")
        return True, f"Notified {args.text}"

    async def send_mail(args: TextArgs):
        log.append(f"send_email:{args.text}")
        return True, f"Sent email {args.text}"

    async def dangerous(args: TextArgs):
        log.append(f"dangerous:{args.text}")
        return True, "Should never run"

    reg.register(ToolDefinition("set_clipboard", "Write clipboard", TextArgs, set_clip, PermissionLevel.SAFE))
    reg.register(ToolDefinition("calculate", "Calculate expression", CalcArgs, calc, PermissionLevel.SAFE))
    reg.register(ToolDefinition("notify", "Send local notice", TextArgs, notify, PermissionLevel.SAFE))
    reg.register(ToolDefinition("send_email", "Send email", TextArgs, send_mail, PermissionLevel.CONFIRMATION_REQUIRED))
    reg.register(ToolDefinition("wipe_disk", "Blocked tool", TextArgs, dangerous, PermissionLevel.BLOCKED))
    return reg


@pytest.mark.asyncio
async def test_multi_step_success_with_mock_planner():
    log: list[str] = []
    reg = _make_registry(log)

    def mock_planner(goal: str, schemas: list[dict]):
        assert "calculate" in [s["name"] for s in schemas]
        return json.dumps([
            {"tool": "calculate", "arguments": {"expr": "6 * 7"}},
            {"tool": "set_clipboard", "arguments": {"text": "42"}},
            {"tool": "notify", "arguments": {"text": "done"}},
        ])

    runner = MultiStepRunner(registry=reg, planner=mock_planner)
    res = await runner.run("Calculate 6 times 7, copy it, and notify me")

    assert res["ok"] is True
    assert res["needs_confirmation"] is False
    assert len(res["steps"]) == 3
    assert log == ["calculate:6 * 7", "set_clipboard:42", "notify:done"]
    assert "42" in res["summary"]
    assert "Copied 42 to clipboard" in res["summary"]
    assert "Notified done" in res["summary"]


@pytest.mark.asyncio
async def test_multi_step_success_with_mock_router_and_step_cap():
    log: list[str] = []
    reg = _make_registry(log)

    class FakeRouter:
        async def generate_fast(self, prompt: str, **kwargs):
            plan = [
                {"tool": "calculate", "arguments": {"expr": "1+1"}},
                {"tool": "set_clipboard", "arguments": {"text": "2"}},
                {"tool": "notify", "arguments": {"text": "a"}},
                {"tool": "notify", "arguments": {"text": "b"}},
                {"tool": "notify", "arguments": {"text": "should_be_capped"}},
            ]
            return SimpleNamespace(text=f"```json\n{json.dumps(plan)}\n```", tool_calls=None)

    runner = MultiStepRunner(registry=reg, router=FakeRouter())
    res = await runner.run("Run 5 steps")

    assert res["ok"] is True
    assert len(res["steps"]) == 4
    assert log == ["calculate:1+1", "set_clipboard:2", "notify:a", "notify:b"]


@pytest.mark.asyncio
async def test_confirmation_required_stops_workflow():
    log: list[str] = []
    reg = _make_registry(log)

    async def mock_planner(goal: str, schemas: list[dict]):
        return [
            {"tool": "calculate", "arguments": {"expr": "10+5"}},
            {"tool": "send_email", "arguments": {"text": "hello"}},
            {"tool": "notify", "arguments": {"text": "after_email"}},
        ]

    runner = MultiStepRunner(registry=reg, planner=mock_planner)
    res = await runner.run("Calculate and email the result")

    assert res["ok"] is False
    assert res["needs_confirmation"] is True
    assert res["pending_confirmation"]["tool"] == "send_email"
    assert len(res["steps"]) == 2
    assert log == ["calculate:10+5"]
    assert "confirm" in res["summary"].lower()
    assert "send_email" in res["summary"]


@pytest.mark.asyncio
async def test_unknown_tool_stops_workflow():
    log: list[str] = []
    reg = _make_registry(log)

    def mock_planner(goal: str, schemas: list[dict]):
        return [
            {"tool": "calculate", "arguments": {"expr": "2+2"}},
            {"tool": "nonexistent_tool", "arguments": {}},
            {"tool": "notify", "arguments": {"text": "should_not_run"}},
        ]

    runner = MultiStepRunner(registry=reg, planner=mock_planner)
    res = await runner.run("Calculate then run unknown tool")

    assert res["ok"] is False
    assert res["needs_confirmation"] is False
    assert "Unknown tool" in res["error"]
    assert len(res["steps"]) == 2
    assert log == ["calculate:2+2"]
    assert "nonexistent_tool" in res["summary"]


@pytest.mark.asyncio
async def test_blocked_tool_stops_workflow():
    log: list[str] = []
    reg = _make_registry(log)

    def mock_planner(goal: str, schemas: list[dict]):
        return [
            {"tool": "wipe_disk", "arguments": {"text": "all"}},
            {"tool": "notify", "arguments": {"text": "after_blocked"}},
        ]

    runner = MultiStepRunner(registry=reg, planner=mock_planner)
    res = await runner.run("Wipe disk")

    assert res["ok"] is False
    assert res["needs_confirmation"] is False
    assert "blocked" in res["error"].lower()
    assert len(res["steps"]) == 1
    assert log == []
