"""Voice notes to tasks: parsing, storage, mock transcription, mock capture.

Live microphone capture and live transcription are not available in this
environment, so those paths are exercised with mocks and marked unverified
in the feature notes. No test here touches the real tasks database.
"""
from __future__ import annotations

import asyncio
from datetime import datetime

import pytest

from app.voicenotes.parse import parse_note
from app.voicenotes.service import VoiceNoteService

NOW = datetime(2026, 11, 30, 9, 0, 0)  # a Monday


class FakeStore:
    def __init__(self):
        self.created = []
        self._next_id = 1

    def create(self, title, description="", due_at=None):
        self.created.append({"title": title, "description": description, "due_at": due_at})
        task_id = self._next_id
        self._next_id += 1
        return task_id


class MockTranscriber:
    def __init__(self, text):
        self.text = text
        self.seen_paths = []

    async def transcribe(self, audio_path):
        self.seen_paths.append(audio_path)
        return self.text


class MockMicrophone:
    def __init__(self, ok=True, result="/tmp/fake-voice-note.wav"):
        self.ok = ok
        self.result = result
        self.seen = []

    async def record_with_vad(self, output_path="/tmp/kaz-ai-voice.wav", max_duration=10.0, **kwargs):
        self.seen.append((output_path, max_duration))
        return self.ok, self.result


def test_stated_date_yields_task_with_that_due_date():
    parsed = parse_note("remind me to push the release tomorrow at 5pm", now=NOW)
    assert parsed.title == "push the release"
    assert parsed.due_iso() == "2026-12-01T17:00:00"


def test_note_without_date_yields_task_with_no_due_date():
    parsed = parse_note("remind me to call mum", now=NOW)
    assert parsed.title == "call mum"
    assert parsed.due is None
    assert parsed.due_iso() is None


def test_task_text_stays_faithful_to_input():
    parsed = parse_note("remind me to email Ada about the contract", now=NOW)
    assert parsed.title == "email Ada about the contract"
    parsed = parse_note("buy oat milk and bread", now=NOW)
    assert parsed.title == "buy oat milk and bread"


def test_weekday_date_only_has_no_time():
    parsed = parse_note("submit the report on Friday", now=NOW)
    assert parsed.title == "submit the report"
    assert parsed.due_iso() == "2026-12-04"
    assert parsed.due_has_time is False


def test_relative_and_named_dates():
    assert parse_note("pay rent in 3 days", now=NOW).due_iso() == "2026-12-03"
    assert parse_note("review the deck next Monday", now=NOW).due_iso() == "2026-12-07"
    assert parse_note("send the invoice on 5 December at 9am", now=NOW).due_iso() == "2026-12-05T09:00:00"
    assert parse_note("call the bank today at noon", now=NOW).due_iso() == "2026-11-30T12:00:00"


def test_from_text_creates_task_in_store():
    store = FakeStore()
    service = VoiceNoteService(store=store)
    task = service.from_text("remind me to push the release tomorrow at 5pm", now=NOW)
    assert task["id"] == 1
    assert task["title"] == "push the release"
    assert task["due_at"] == "2026-12-01T17:00:00"
    assert store.created[0]["title"] == "push the release"
    assert store.created[0]["due_at"] == "2026-12-01T17:00:00"


def test_from_text_without_date_stores_no_due_date():
    store = FakeStore()
    service = VoiceNoteService(store=store)
    task = service.from_text("buy milk", now=NOW)
    assert task["title"] == "buy milk"
    assert task["due_at"] is None
    assert store.created[0]["due_at"] is None


def test_from_audio_uses_mock_transcription():
    store = FakeStore()
    service = VoiceNoteService(
        store=store,
        transcriber=MockTranscriber("remind me to push the release tomorrow at 5pm"),
    )
    task = asyncio.run(service.from_audio("/tmp/fake-voice-note.wav", now=NOW))
    assert task["title"] == "push the release"
    assert task["due_at"] == "2026-12-01T17:00:00"


def test_capture_uses_mock_microphone_and_transcriber():
    store = FakeStore()
    mic = MockMicrophone()
    service = VoiceNoteService(
        store=store,
        transcriber=MockTranscriber("call mum tomorrow"),
        microphone=mic,
    )
    task = asyncio.run(service.capture(now=NOW))
    assert task["title"] == "call mum"
    assert task["due_at"] == "2026-12-01"
    assert mic.seen, "microphone was never asked to record"


def test_empty_note_is_rejected():
    with pytest.raises(ValueError):
        parse_note("   ", now=NOW)
    with pytest.raises(ValueError):
        parse_note("tomorrow at 5pm", now=NOW)
