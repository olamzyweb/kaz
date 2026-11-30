"""Voice notes to tasks.

Record a short voice note, transcribe it with the existing STT path, and
create a task in the existing tasks store. Parsing keeps the speaker's
own words and only adds a due date when one was actually stated.
"""
from __future__ import annotations

from app.voicenotes.parse import ParsedNote, parse_note
from app.voicenotes.service import VoiceNoteService, capture_voice_note

__all__ = ["ParsedNote", "parse_note", "VoiceNoteService", "capture_voice_note"]
