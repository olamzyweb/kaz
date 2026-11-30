"""Session control for the Interview Copilot.

Owns the loop: capture a chunk, transcribe it, detect a question or coding
task, answer from the router, and put the answer first in the response feed.
Start, stop, pause, resume, and emergency stop are all here, plus the CLI.
"""
from __future__ import annotations
import argparse
import asyncio
import logging
import time
from pathlib import Path
from typing import Optional

from app.copilot.answer import CopilotAnswerer, MockProvider
from app.copilot.capture import MonitorCapture, check_capture_available
from app.copilot.cv import CVStore
from app.copilot.detect import detect
from app.copilot.overlay import CopilotOverlay
from app.copilot.screen import ScreenAssist
from app.copilot.store import CopilotStore
from app.copilot.transcriber import CopilotTranscriber

logger = logging.getLogger("kaz-ai.copilot")

STATES = ("idle", "listening", "paused", "stopped")


class CopilotSession:
    def __init__(self, capture: Optional[MonitorCapture] = None,
                 transcriber: Optional[CopilotTranscriber] = None,
                 answerer: Optional[CopilotAnswerer] = None,
                 store: Optional[CopilotStore] = None,
                 chunk_seconds: int = 4, followup_context: int = 5,
                 code_language: Optional[str] = None,
                 screen_assist: str = "smart", cv_path: Optional[str] = None,
                 overlay: Optional[CopilotOverlay] = None):
        self.capture = capture or MonitorCapture(chunk_seconds=chunk_seconds)
        self.transcriber = transcriber or CopilotTranscriber()
        self.answerer = answerer or CopilotAnswerer()
        self.store = store or CopilotStore()
        self.followup_context = max(0, int(followup_context))
        self.code_language = code_language
        self.screen_assist = ScreenAssist(mode=screen_assist)
        self.cv = CVStore()
        if cv_path:
            self.cv.load(cv_path)
            self.answerer.cv_context = self.cv.context()
        self.overlay = overlay
        self.state = "idle"
        self.started_at: Optional[float] = None
        self._task: Optional[asyncio.Task] = None

    # ---- status ----
    def status(self) -> dict:
        capture_ok, capture_msg = check_capture_available()
        return {
            "state": self.state,
            "capture_ok": capture_ok,
            "capture": capture_msg,
            "transcription": self.transcriber.status(),
            "screen_assist": self.screen_assist.mode,
            "cv_loaded": self.cv.loaded,
            "transcript_entries": len(self.store.transcript()),
            "answers": len(self.store.answered()),
            "reading_id": self.store.reading_id,
            "uptime_seconds": round(time.time() - self.started_at, 1) if self.started_at else 0,
        }

    # ---- lifecycle ----
    def start(self, max_chunks: Optional[int] = None) -> asyncio.Task:
        if self.state == "listening":
            return self._task
        self.state = "listening"
        self.started_at = time.time()
        self._task = asyncio.ensure_future(self.run(max_chunks=max_chunks))
        return self._task

    def pause(self) -> None:
        if self.state == "listening":
            self.state = "paused"
            self.store.pause()

    def resume(self) -> None:
        if self.state == "paused":
            self.state = "listening"
            self.store.resume()

    def stop(self) -> None:
        self.state = "stopped"
        self.capture.stop()
        self.store.stop_reading()
        if self._task is not None and not self._task.done():
            self._task.cancel()

    def emergency_stop(self) -> None:
        """Stop listening, screen capture, and answers immediately."""
        self.stop()
        self.store.clear()
        if self.overlay is not None:
            self.overlay.hide()
        logger.warning("Copilot emergency stop: listening, capture and answers halted")

    async def capture_screen(self, question: str) -> str:
        """Manual Screen Assist: capture now and describe it for this question."""
        from app.copilot.screen import capture_screenshot
        shot = capture_screenshot()
        context = await self.screen_assist.describe(question, shot) if shot is not None else ""
        self.answerer.screen_context = context
        return context

    # ---- loop ----
    async def process_chunk(self, chunk: Path) -> bool:
        """Transcribe one chunk and answer it if it asks something. True if answered."""
        text = await self.transcriber.transcribe_chunk(chunk)
        if not text:
            return False
        self.store.add_transcript(text)
        detection = detect(text, self.code_language)
        if detection.kind == "statement":
            return False
        if self.screen_assist.mode == "smart":
            self.answerer.screen_context = await self.screen_assist.context_for(detection.text)
        history = self.store.history(self.followup_context)
        answer = await self.answerer.answer(detection, history)
        entry = self.store.add_qa(detection.text, answer, detection.kind)
        self.store.start_reading(entry.qid)
        if self.overlay is not None:
            self.overlay.show_answer(answer)
        return True

    async def run(self, max_chunks: Optional[int] = None) -> None:
        count = 0
        try:
            while self.state in ("listening", "paused"):
                if self.state == "paused":
                    await asyncio.sleep(0.5)
                    continue
                chunk = await self.capture.capture_chunk_async()
                if chunk is None:
                    await asyncio.sleep(0.5)
                    continue
                await self.process_chunk(chunk)
                count += 1
                if max_chunks is not None and count >= max_chunks:
                    break
        except asyncio.CancelledError:
            pass
        finally:
            if self.state in ("listening", "paused"):
                self.state = "stopped"


def build_session(mock: bool = False, **kwargs) -> CopilotSession:
    """Build a session from the copilot config block, with user overrides applied."""
    from app.core.config import get_config
    cfg = get_config()
    chunk_seconds = int(cfg.get("copilot.chunk_seconds", 4))
    followup = int(cfg.get("copilot.followup_context", 5))
    code_language = cfg.get("copilot.code_language", "python")
    screen_assist = cfg.get("copilot.screen_assist", "smart")
    cv_path = cfg.get("copilot.cv_path", None)
    answerer = None
    if mock:
        answerer = CopilotAnswerer(provider=MockProvider("Mock answer."))
    return CopilotSession(chunk_seconds=chunk_seconds, followup_context=followup,
                          code_language=code_language, screen_assist=screen_assist,
                          cv_path=cv_path, answerer=answerer, **kwargs)


def main(argv: Optional[list] = None) -> int:
    parser = argparse.ArgumentParser(prog="kaz-ai copilot")
    sub = parser.add_subparsers(dest="command", required=True)
    start = sub.add_parser("start", help="start listening on the monitor source")
    start.add_argument("--mock", action="store_true", help="answer with the mock provider")
    start.add_argument("--max-chunks", type=int, default=0, help="stop after N chunks (0 = run until Ctrl-C)")
    sub.add_parser("status", help="show capture and transcription status")
    args = parser.parse_args(argv)

    if args.command == "status":
        session = build_session()
        for key, value in session.status().items():
            print(f"{key}: {value}")
        return 0

    session = build_session(mock=args.mock)
    print(session.status()["capture"])
    print(session.transcriber.status())
    try:
        asyncio.get_event_loop().run_until_complete(
            session.start(max_chunks=args.max_chunks or None))
    except KeyboardInterrupt:
        session.stop()
    print(f"Stopped. {len(session.store.answered())} answers, "
          f"{len(session.store.transcript())} transcript entries.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
