"""Tests for meeting notes to action items (app/meetings/).

Uses a mock transcript and a mock provider. No real audio, no Groq key,
no network: live transcription is unverified and deliberately not tested here.
"""
import asyncio
from pathlib import Path

import pytest

from app.ai.provider import AIResponse
from app.meetings.extract import extract_notes, parse_provider_notes, to_markdown
from app.meetings.notes import build_notes, process_recording, save_notes_markdown, store_notes

TRANSCRIPT = (
    "We decided to launch the new pricing in March. "
    "Sarah to update the pricing page before Friday. "
    "Toluwani will send the deck by Friday. "
    "We need to confirm the venue. "
    "What is the budget for the launch? "
    "Emeka should review the contract."
)

PROVIDER_TEXT = (
    "DECISIONS\n"
    "- Launch the new pricing in March\n"
    "ACTION ITEMS\n"
    "- Sarah - update the pricing page\n"
    "- Unassigned - confirm the venue\n"
    "- Nobody - buy a yacht for the team\n"
    "OPEN QUESTIONS\n"
    "- What is the budget for the launch?\n"
)


class MockProvider:
    """Stands in for the AI router: returns canned notes, including one invented item."""

    def __init__(self, text: str = PROVIDER_TEXT):
        self.text = text
        self.prompts = []

    async def generate_fast(self, prompt: str, **kwargs):
        self.prompts.append(prompt)
        return AIResponse(text=self.text)


class MockSTT:
    def __init__(self, transcript: str):
        self.transcript = transcript
        self.paths = []

    async def transcribe(self, audio_path: str) -> str:
        self.paths.append(audio_path)
        return self.transcript


def test_extract_decisions_and_actions():
    notes = extract_notes(TRANSCRIPT)
    assert not notes.empty
    assert any("pricing" in d.lower() and "march" in d.lower() for d in notes.decisions)
    owners = {item.owner: item.text for item in notes.action_items}
    assert owners.get("Sarah") is not None and "pricing page" in owners["Sarah"].lower()
    assert owners.get("Toluwani") is not None and "deck" in owners["Toluwani"].lower()
    assert owners.get("Emeka") is not None and "contract" in owners["Emeka"].lower()


def test_extract_unassigned_stays_unassigned():
    notes = extract_notes(TRANSCRIPT)
    unassigned = [a for a in notes.action_items if a.owner is None]
    assert unassigned, "expected at least one action with no stated owner"
    assert any("venue" in a.text.lower() for a in unassigned)
    assert all(a.display_owner == "Unassigned" for a in unassigned)
    markdown = to_markdown(notes)
    assert "[Unassigned] We need to confirm the venue" in markdown


def test_extract_open_questions():
    notes = extract_notes(TRANSCRIPT)
    assert any("budget" in q.lower() for q in notes.open_questions)


def test_extract_due_date():
    notes = extract_notes(TRANSCRIPT)
    deck = [a for a in notes.action_items if "deck" in a.text.lower()]
    assert deck and deck[0].due is not None and "friday" in deck[0].due.lower()


def test_empty_transcript_is_honest():
    notes = extract_notes("")
    assert notes.empty
    assert notes.decisions == [] and notes.action_items == [] and notes.open_questions == []
    assert "empty" in notes.empty_reason.lower()
    assert "empty" in to_markdown(notes).lower()


def test_too_short_transcript_is_honest():
    notes = extract_notes("Hello yes.")
    assert notes.empty
    assert notes.decisions == [] and notes.action_items == []
    assert "too short" in notes.empty_reason.lower()


def test_build_notes_with_mock_provider_drops_invented_items():
    notes = asyncio.run(build_notes(TRANSCRIPT, provider=MockProvider()))
    assert not notes.empty
    assert not any("yacht" in a.text.lower() for a in notes.action_items)
    assert not any("yacht" in d.lower() for d in notes.decisions)
    assert any("budget" in q.lower() for q in notes.open_questions)


def test_build_notes_provider_failure_falls_back_to_rules():
    class FailingProvider:
        async def generate_fast(self, prompt: str, **kwargs):
            raise RuntimeError("provider down")

    notes = asyncio.run(build_notes(TRANSCRIPT, provider=FailingProvider()))
    assert not notes.empty
    assert notes.decisions and notes.action_items


def test_parse_provider_notes_marks_unassigned():
    parsed = parse_provider_notes(PROVIDER_TEXT)
    owners = {a.owner for a in parsed.action_items}
    assert "Sarah" in owners
    assert None in owners


def test_process_recording_from_transcript_file(tmp_path):
    transcript_file = tmp_path / "transcript.txt"
    transcript_file.write_text(TRANSCRIPT)
    notes, transcript = asyncio.run(process_recording(transcript_file))
    assert transcript == TRANSCRIPT
    assert notes.decisions and notes.action_items
    assert any(a.owner is None for a in notes.action_items)


def test_process_recording_from_audio_with_mock_stt(tmp_path):
    audio = tmp_path / "meeting.ogg"
    audio.write_bytes(b"fake audio")
    notes, _ = asyncio.run(process_recording(audio, stt=MockSTT(TRANSCRIPT)))
    assert any("pricing" in d.lower() for d in notes.decisions)
    assert any(a.owner == "Sarah" for a in notes.action_items)


def test_save_and_store_notes(tmp_path):
    from app.memory.store import MemoryStore

    notes = extract_notes(TRANSCRIPT, title="Pricing meeting")
    path = save_notes_markdown(notes, out_dir=tmp_path)
    assert path.exists()
    saved = path.read_text()
    assert "## Decisions" in saved and "## Action items" in saved and "## Open questions" in saved
    store = MemoryStore(db_path=tmp_path / "kaz-test.db")
    note_id = store_notes(notes, store=store)
    assert note_id is not None
    found = store.search_notes("Pricing meeting")
    assert found and "pricing" in found[0]["content"].lower()


def test_empty_notes_are_not_stored(tmp_path):
    from app.memory.store import MemoryStore

    notes = extract_notes("")
    store = MemoryStore(db_path=tmp_path / "kaz-test.db")
    assert store_notes(notes, store=store) is None
    assert store.search_notes("meeting") == []


def test_cli_from_transcript_file(tmp_path, capsys):
    from app.meetings.notes import run_cli

    transcript_file = tmp_path / "transcript.txt"
    transcript_file.write_text(TRANSCRIPT)
    code = asyncio.run(run_cli([str(transcript_file), "--out-dir", str(tmp_path), "--no-store"]))
    assert code == 0
    out = capsys.readouterr().out
    assert "## Decisions" in out and "Saved to" in out
    assert list(tmp_path.glob("meeting-notes-*.md"))
