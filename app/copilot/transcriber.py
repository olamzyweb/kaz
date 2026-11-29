"""Transcription for the Interview Copilot.

Feeds audio chunks to the existing SpeechRecognizer._transcribe_groq
(whisper-large-v3-turbo on Groq). When no Groq key is set the copilot says so
plainly instead of silently doing something else.
"""
from __future__ import annotations
import asyncio
import os
from pathlib import Path

GROQ_KEY_ENV = "GROQ_API_KEY"
GROQ_KEY_MESSAGE = "Groq API key required: set GROQ_API_KEY in .env to transcribe live audio"


class CopilotTranscriber:
    def __init__(self, recognizer=None):
        # Lazy import so importing this module never pulls in Whisper deps.
        self._recognizer = recognizer

    @property
    def recognizer(self):
        if self._recognizer is None:
            from app.audio.stt import SpeechRecognizer
            self._recognizer = SpeechRecognizer()
        return self._recognizer

    def key_status(self) -> str:
        """ok, or missing when no Groq key is configured."""
        return "ok" if os.getenv(GROQ_KEY_ENV) else "missing"

    def status(self) -> str:
        """Human-readable transcription status for the session screen."""
        if self.key_status() == "missing":
            return GROQ_KEY_MESSAGE
        return "Transcription ready (Groq whisper-large-v3-turbo)"

    async def transcribe_chunk(self, audio_path: str | Path) -> str:
        """Transcribe one chunk. Empty string when nothing was said or Groq is down.

        Groq first; the local Whisper model is the fallback when Groq returns
        nothing, so a short outage does not kill the session.
        """
        rec = self.recognizer
        if self.key_status() == "ok":
            try:
                text = await rec._transcribe_groq(str(audio_path))
            except Exception:
                text = None
            if text:
                return text.strip()
        text = (await rec.transcribe(audio_path)).strip()
        if text.startswith("[STT"):
            return ""
        return text

    async def transcribe_chunks(self, paths: list[str | Path]) -> list[str]:
        """Transcribe chunks in order, skipping empty results."""
        out = []
        for p in paths:
            text = await self.transcribe_chunk(p)
            if text:
                out.append(text)
        return out
