"""Session store for the Interview Copilot.

Holds the live transcript, the response feed (latest answer first), and the
Answered Q and A list (latest first), plus START/STOP READING markers and
Pause/Replay state. Plain in-memory lists, no persistence in phase 1.
"""
from __future__ import annotations
import time
from dataclasses import dataclass, field
from typing import Optional


@dataclass
class TranscriptEntry:
    seq: int
    text: str
    ts: float = field(default_factory=time.time)


@dataclass
class QAEntry:
    qid: int
    question: str
    answer: str
    kind: str = "question"  # question | coding
    ts: float = field(default_factory=time.time)
    reading: bool = False


class CopilotStore:
    def __init__(self):
        self._transcript: list[TranscriptEntry] = []
        self._qa: list[QAEntry] = []
        self._seq = 0
        self._qid = 0
        self.paused = False
        self.reading_id: Optional[int] = None

    # ---- transcript ----
    def add_transcript(self, text: str) -> Optional[TranscriptEntry]:
        text = (text or "").strip()
        if not text:
            return None
        self._seq += 1
        entry = TranscriptEntry(seq=self._seq, text=text)
        self._transcript.append(entry)
        return entry

    def transcript(self) -> list[TranscriptEntry]:
        return list(self._transcript)

    def transcript_text(self, last_n: Optional[int] = None) -> str:
        entries = self._transcript[-last_n:] if last_n else self._transcript
        return " ".join(e.text for e in entries)

    # ---- questions and answers ----
    def add_qa(self, question: str, answer: str, kind: str = "question") -> QAEntry:
        self._qid += 1
        entry = QAEntry(qid=self._qid, question=question, answer=answer, kind=kind)
        self._qa.append(entry)
        return entry

    def feed(self) -> list[QAEntry]:
        """Response feed, latest answer first."""
        return list(reversed(self._qa))

    def answered(self) -> list[QAEntry]:
        """Answered Q and A, latest first."""
        return list(reversed(self._qa))

    def last_answer(self) -> Optional[QAEntry]:
        return self._qa[-1] if self._qa else None

    def history(self, last_n: int = 5) -> list[QAEntry]:
        """Last N Q and A pairs, oldest first, for follow-up context."""
        return self._qa[-last_n:] if last_n > 0 else []

    # ---- reading markers, pause, replay ----
    def start_reading(self, qid: int) -> Optional[QAEntry]:
        """Mark one answer as START READING. Returns the entry or None."""
        self.stop_reading()
        for entry in self._qa:
            if entry.qid == qid:
                entry.reading = True
                self.reading_id = qid
                return entry
        return None

    def stop_reading(self) -> None:
        """STOP READING: clear the reading marker."""
        for entry in self._qa:
            entry.reading = False
        self.reading_id = None

    def pause(self) -> None:
        self.paused = True

    def resume(self) -> None:
        self.paused = False

    def replay(self) -> Optional[QAEntry]:
        """Replay the latest answer (re-read it)."""
        return self.last_answer()

    def clear(self) -> None:
        self._transcript.clear()
        self._qa.clear()
        self.stop_reading()
        self.paused = False
