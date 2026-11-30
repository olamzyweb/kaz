"""Tool and daemon lifecycle helpers for Interview Copilot."""
from __future__ import annotations

import logging
from typing import Literal, Optional, Tuple
from pydantic import BaseModel

from app.copilot.overlay import CopilotOverlay
from app.copilot.session import CopilotSession, build_session

logger = logging.getLogger("kaz-ai.copilot")
_session: Optional[CopilotSession] = None


class InterviewCopilotArgs(BaseModel):
    action: Literal["start", "stop", "pause", "resume", "status", "toggle", "area"] = "start"
    question: str = "What is shown here?"  # only used by the "area" action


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
        logger.info("Interview Copilot resumed")
        if session.overlay is not None:
            session.overlay.show_state("Listening", "Interview Copilot resumed.")
        return True, "Interview Copilot resumed."
    session.start()
    logger.info("Interview Copilot started (listening to computer audio)")
    if session.overlay is not None:
        session.overlay.show_state("Listening", "Interview Copilot active. Listening to computer audio.")
    return True, "Interview Copilot started. Listening to computer audio."


async def stop_copilot() -> Tuple[bool, str]:
    global _session
    if _session is None or _session.state in ("idle", "stopped"):
        return True, "Interview Copilot is not running."
    _session.stop()
    logger.info("Interview Copilot stopped")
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
        ok, msg = await stop_copilot()
    else:
        ok, msg = await start_copilot()
    try:
        from app.ui.bridge import send_reply
        send_reply(msg)
    except Exception:
        pass
    return ok, msg


def copilot_status_text() -> str:
    if _session is None:
        return "Interview Copilot is idle (not started)."
    st = _session.status()
    return (
        f"Interview Copilot is {st['state']}. "
        f"{st['answers']} answers, {st['transcript_entries']} transcript entries."
    )


async def describe_selected_area(question: str) -> Tuple[bool, str]:
    """Drag a rectangle on screen and answer the question from that area.

    The drag is a deliberate user gesture: it blocks until release or
    Escape, so never call it from the transcription hot path. Empty answer
    means cancelled, capture failed, or Screen Assist is off.
    """
    session = _ensure_session()
    answer = await session.screen_assist.describe_selected_area(question)
    if not answer:
        return True, "No area selected, or Screen Assist is off."
    return True, answer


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
    if action == "area":
        return await describe_selected_area(args.question or "What is shown here?")
    return False, f"Unknown Interview Copilot action: {action}"
