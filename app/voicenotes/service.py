"""Voice notes to tasks: record, transcribe, parse, store.

Reuses the existing microphone and STT path (app.audio.microphone,
app.audio.stt) and the existing tasks store (app.memory.tasks). The
transcriber, microphone and store are injectable so tests can pass mocks
and the live path is never needed to exercise parsing and storage.
"""
from __future__ import annotations

import asyncio
from datetime import datetime
from pathlib import Path

from pydantic import BaseModel

from app.voicenotes.parse import parse_note

DEFAULT_OUTPUT_PATH = "/tmp/kaz-ai-voice-note.wav"


def _default_max_duration() -> float:
    try:
        from app.core.config import get_config
        return float(get_config().get("speech.stt.max_duration", 30))
    except Exception:
        return 30.0


class VoiceNoteService:
    def __init__(self, store=None, transcriber=None, microphone=None, now=None):
        self._store = store
        self._transcriber = transcriber
        self._microphone = microphone
        self._now = now

    @property
    def store(self):
        if self._store is None:
            from app.memory.tasks import TaskStore
            self._store = TaskStore()
        return self._store

    @property
    def transcriber(self):
        if self._transcriber is None:
            from app.audio.stt import SpeechRecognizer
            self._transcriber = SpeechRecognizer()
        return self._transcriber

    @property
    def microphone(self):
        if self._microphone is None:
            from app.audio.microphone import Microphone
            self._microphone = Microphone()
        return self._microphone

    def _now_value(self, now: datetime | None) -> datetime | None:
        if now is not None:
            return now
        return self._now() if callable(self._now) else self._now

    def from_text(self, text: str, now: datetime | None = None) -> dict:
        """Parse spoken words and create the task. Text fallback for the CLI and tests."""
        parsed = parse_note(text, now=self._now_value(now))
        due_at = parsed.due_iso()
        description = parsed.raw if parsed.raw != parsed.title else ""
        task_id = self.store.create(parsed.title, description, due_at)
        return {"id": task_id, "title": parsed.title, "due_at": due_at, "transcript": parsed.raw}

    async def from_audio(self, audio_path: str | Path, now: datetime | None = None) -> dict:
        """Transcribe a recorded file, then create the task from the words."""
        text = (await self.transcriber.transcribe(str(audio_path))).strip()
        if not text or text.startswith("[STT"):
            raise RuntimeError("transcription produced no usable text")
        return self.from_text(text, now=now)

    async def capture(
        self,
        max_duration: float | None = None,
        output_path: str = DEFAULT_OUTPUT_PATH,
        now: datetime | None = None,
    ) -> dict:
        """Record a short voice note with VAD, transcribe it, create the task."""
        ok, result = await self.microphone.record_with_vad(
            output_path=output_path,
            max_duration=max_duration or _default_max_duration(),
        )
        if not ok:
            raise RuntimeError(result)
        return await self.from_audio(result, now=now)


async def capture_voice_note(
    text: str | None = None,
    max_duration: float | None = None,
    service: VoiceNoteService | None = None,
) -> dict:
    """One call entry for main.py: text fallback, otherwise record and transcribe."""
    service = service or VoiceNoteService()
    if text:
        return service.from_text(text)
    return await service.capture(max_duration=max_duration)


class VoiceNoteArgs(BaseModel):
    pass


async def voice_note_tool(_args: VoiceNoteArgs) -> tuple[bool, str]:
    """Tool wrapper for main.py: record a voice note and create a task from it."""
    try:
        task = await capture_voice_note()
    except Exception as e:
        return False, f"I couldn't capture that voice note: {e}"
    due = task["due_at"] or "no due date"
    return True, f"Task added: {task['title']}, due {due}."


def main_sync(text: str | None = None, max_duration: float | None = None) -> dict:
    if text:
        return VoiceNoteService().from_text(text)
    return asyncio.run(VoiceNoteService().capture(max_duration=max_duration))
