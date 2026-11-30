"""Tests for launching and toggling Interview Copilot via voice, text, tool, and hotkey."""
from __future__ import annotations

import pytest
from unittest.mock import MagicMock

from app.tools import copilot as copilot_tool
from app.tools.registry import ToolRegistry, ToolDefinition, PermissionLevel


class FakeOverlay:
    def __init__(self):
        self.states = []

    def show_state(self, state: str, text: str = ""):
        self.states.append((state, text))

    def show(self, state: str, text: str = ""):
        self.states.append((state, text))

    def update(self, state: str, text: str = ""):
        self.states.append((state, text))

    def hide(self):
        self.states.append(("hidden", ""))


class FakeSession:
    def __init__(self):
        self.state = "idle"
        self.overlay = FakeOverlay()

    def start(self, max_chunks=None):
        self.state = "listening"
        return MagicMock()

    def pause(self):
        if self.state == "listening":
            self.state = "paused"

    def resume(self):
        if self.state == "paused":
            self.state = "listening"

    def stop(self):
        self.state = "stopped"

    def status(self):
        return {"state": self.state, "answers": 2, "transcript_entries": 5}


@pytest.mark.asyncio
async def test_copilot_tool_lifecycle(monkeypatch):
    copilot_tool._session = None
    monkeypatch.setattr(copilot_tool, "build_session", lambda **kw: FakeSession())

    ok, msg = await copilot_tool.interview_copilot_tool(copilot_tool.InterviewCopilotArgs(action="start"))
    assert ok and "started" in msg.lower()
    assert copilot_tool.get_copilot_session().state == "listening"

    ok, msg = await copilot_tool.interview_copilot_tool(copilot_tool.InterviewCopilotArgs(action="pause"))
    assert ok and "paused" in msg.lower()
    assert copilot_tool.get_copilot_session().state == "paused"

    ok, msg = await copilot_tool.interview_copilot_tool(copilot_tool.InterviewCopilotArgs(action="resume"))
    assert ok and "resumed" in msg.lower()
    assert copilot_tool.get_copilot_session().state == "listening"

    ok, msg = await copilot_tool.interview_copilot_tool(copilot_tool.InterviewCopilotArgs(action="status"))
    assert ok and "listening" in msg.lower()

    ok, msg = await copilot_tool.interview_copilot_tool(copilot_tool.InterviewCopilotArgs(action="toggle"))
    assert ok and "stopped" in msg.lower()
    assert copilot_tool.get_copilot_session().state == "stopped"

    ok, msg = await copilot_tool.interview_copilot_tool(copilot_tool.InterviewCopilotArgs(action="toggle"))
    assert ok and "started" in msg.lower()
    assert copilot_tool.get_copilot_session().state == "listening"


@pytest.mark.asyncio
async def test_process_user_command_copilot_phrases(monkeypatch):
    import app.main as main_mod

    copilot_tool._session = None
    monkeypatch.setattr(copilot_tool, "build_session", lambda **kw: FakeSession())

    reg = ToolRegistry()
    reg.register(
        ToolDefinition(
            "interview_copilot",
            "Control Interview Copilot",
            copilot_tool.InterviewCopilotArgs,
            copilot_tool.interview_copilot_tool,
            PermissionLevel.SAFE,
        )
    )

    class FakeTTS:
        def __init__(self):
            self.spoken = []

        async def speak(self, text: str, **kw):
            self.spoken.append(text)

    overlay = FakeOverlay()
    tts = FakeTTS()
    router = MagicMock()

    resp = await main_mod.process_user_command("start interview copilot", overlay, tts, reg, router)
    assert "started" in resp.lower()
    assert copilot_tool.get_copilot_session().state == "listening"

    resp = await main_mod.process_user_command("stop copilot", overlay, tts, reg, router)
    assert "stopped" in resp.lower()
    assert copilot_tool.get_copilot_session().state == "stopped"

    resp = await main_mod.process_user_command("spin up interview copilot", overlay, tts, reg, router)
    assert "started" in resp.lower()
    assert copilot_tool.get_copilot_session().state == "listening"
