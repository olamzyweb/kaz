"""Tool and daemon lifecycle helpers for Interview Copilot."""
from __future__ import annotations

from typing import Literal, Optional, Tuple
from pydantic import BaseModel

from app.copilot.overlay import CopilotOverlay
from app.copilot.session import CopilotSession, build_session

_session: Optional[CopilotSession] = None


class InterviewCopilotArgs(BaseModel):
    action: Literal["start", "stop", "pause", "resume", "status", "toggle"] = "start"


def get_copilot_session() -> Optional[CopilotSession]:
    return _session


def _ensure_session() -> CopilotSession:
    global _session
    if _session is None or _session.state == "stopped":
        _session = build_session(overlay=CopilotOverlay())
    return _session


async def start_copilot() -> Tuple[bool, str]:
    session = _ensure_session()
    if session.state == "listening":
        return True, "Interview Copilot is already running."
    if session.state == "paused":
        session.resume()
        if session.overlay is not None:
            session.overlay.show_state("Listening", "Interview Copilot resumed.")
        return True, "Interview Copilot resumed."
    session.start()
    if session.overlay is not None:
        session.overlay.show_state("Listening", "Interview Copilot active. Listening to computer audio.")
    return True, "Interview Copilot started. Listening to computer audio."


async def stop_copilot() -> Tuple[bool, str]:
    global _session
    if _session is None or _session.state in ("idle", "stopped"):
        return True, "Interview Copilot is not running."
    _session.stop()
    if _session.overlay is not None:
        _session.overlay.hide()
    return True, "Interview Copilot stopped."


async def pause_copilot() -> Tuple[bool, str]:
    if _session is None or _session.state != "listening":
        return False, "Interview Copilot is not currently listening."
    _session.pause()
    if _session.overlay is not None:
        _session.overlay.show_state("Idle", "Interview Copilot paused.")
    return True, "Interview Copilot paused."


async def resume_copilot() -> Tuple[bool, str]:
    if _session is None or _session.state != "paused":
        return await start_copilot()
    _session.resume()
    if _session.overlay is not None:
        _session.overlay.show_state("Listening", "Interview Copilot resumed.")
    return True, "Interview Copilot resumed."


async def toggle_copilot() -> Tuple[bool, str]:
    if _session is not None and _session.state in ("listening", "paused"):
        return await stop_copilot()
    return await start_copilot()


def copilot_status_text() -> str:
    if _session is None:
        return "Interview Copilot is idle (not started)."
    st = _session.status()
    return (
        f"Interview Copilot is {st['state']}. "
        f"{st['answers']} answers, {st['transcript_entries']} transcript entries."
    )


async def interview_copilot_tool(args: InterviewCopilotArgs) -> Tuple[bool, str]:
    action = (args.action or "start").lower()
    if action == "start":
        return await start_copilot()
    if action == "stop":
        return await stop_copilot()
    if action == "pause":
        return await pause_copilot()
    if action == "resume":
        return await resume_copilot()
    if action == "toggle":
        return await toggle_copilot()
    if action == "status":
        return True, copilot_status_text()
    return False, f"Unknown Interview Copilot action: {action}"
