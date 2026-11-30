"""Meeting notes pipeline: transcribe audio, extract notes, save and store.

Takes a meeting recording (an audio file, or a folder produced by the
record_meeting flow with meeting.ogg and transcript.txt), transcribes it with
the existing SpeechRecognizer path (Groq Whisper first, local faster-whisper
fallback), extracts structured notes, saves them as markdown and stores them
in the existing memory store (the notes table) so they can be found later.

CLI: python -m app.meetings.notes <audio-file-or-folder> [--title ...] [--out-dir ...]
"""
from __future__ import annotations

import argparse
import asyncio
import datetime
import logging
from pathlib import Path

from app.meetings.extract import (
    DEFAULT_MIN_WORDS,
    MeetingNotes,
    extract_notes,
    parse_provider_notes,
    refine_with_provider,
    to_markdown,
)

log = logging.getLogger("kaz-ai.meetings")

DEFAULT_NOTES_DIR = "~/Documents/KAZ Meetings"

PROVIDER_PROMPT = (
    "Write meeting notes from this transcript. Use exactly these sections:\n"
    "DECISIONS\nACTION ITEMS\nOPEN QUESTIONS\n"
    "One item per line, starting with '- '. For action items write "
    "'Owner - task' when an owner is stated in the transcript, otherwise "
    "'Unassigned - task'. Only use facts stated in the transcript. "
    "Do not invent decisions, owners, action items or dates.\n\nTRANSCRIPT:\n"
)


def _config_value(key: str, default):
    try:
        from app.core.config import get_config
        return get_config().get(key, default)
    except Exception:
        return default


def _min_words() -> int:
    return int(_config_value("meetings.min_words", DEFAULT_MIN_WORDS))


def _notes_dir() -> Path:
    return Path(str(_config_value("meetings.notes_dir", DEFAULT_NOTES_DIR))).expanduser()


async def _provider_text(provider, prompt: str) -> str | None:
    """Call a provider in either shape: an AIRouter-like object with
    generate_fast, or a plain async callable taking the prompt."""
    try:
        if hasattr(provider, "generate_fast"):
            resp = await provider.generate_fast(prompt, tier="general")
            return (resp.text or "").strip() if resp is not None else None
        if callable(provider):
            result = provider(prompt)
            if asyncio.iscoroutine(result):
                result = await result
            return (result or "").strip() or None
    except Exception as e:
        log.warning("Meeting notes provider failed: %s", e)
    return None


async def build_notes(transcript: str, title: str = "Meeting notes",
                      provider=None) -> MeetingNotes:
    """Extract notes from a transcript, optionally refined by a provider.

    The provider path is only a refinement: its items are checked against
    the transcript before they are kept, and the rule based result is the
    fallback when the provider fails or returns nothing usable.
    """
    notes = extract_notes(transcript, title=title, min_words=_min_words())
    if notes.empty or provider is None:
        return notes
    text = await _provider_text(provider, PROVIDER_PROMPT + transcript[:60000])
    if not text:
        return notes
    parsed = parse_provider_notes(text)
    return refine_with_provider(notes, parsed)


async def transcribe_audio(audio_path: str | Path, stt=None) -> str:
    """Transcribe an audio file with the existing STT path."""
    from app.audio.stt import SpeechRecognizer
    recognizer = stt or SpeechRecognizer()
    return (await recognizer.transcribe(str(audio_path))).strip()


def resolve_recording(path: str | Path) -> tuple[Path | None, Path | None]:
    """Resolve an audio file or a record_meeting folder.

    Returns (audio_path, transcript_path). A folder prefers its saved
    transcript.txt when present, so a finished recording is not
    transcribed twice.
    """
    p = Path(path)
    if p.is_dir():
        transcript = p / "transcript.txt"
        audio = p / "meeting.ogg"
        return (audio if audio.exists() else None,
                transcript if transcript.exists() else None)
    if p.suffix.lower() == ".txt":
        return None, p
    return p, None


async def process_audio(audio_path: str | Path, title: str | None = None,
                        provider=None, stt=None) -> tuple[MeetingNotes, str]:
    """Transcribe an audio file and build notes. Returns (notes, transcript)."""
    transcript = await transcribe_audio(audio_path, stt=stt)
    label = title or f"Meeting notes, {Path(audio_path).stem}"
    notes = await build_notes(transcript, title=label, provider=provider)
    return notes, transcript


async def process_recording(path: str | Path, title: str | None = None,
                            provider=None, stt=None) -> tuple[MeetingNotes, str]:
    """Process an audio file, a transcript file, or a record_meeting folder."""
    audio, transcript_path = resolve_recording(path)
    if transcript_path is not None:
        transcript = transcript_path.read_text(encoding="utf-8").strip()
        label = title or f"Meeting notes, {Path(path).stem}"
        return await build_notes(transcript, title=label, provider=provider), transcript
    if audio is None or not audio.exists():
        raise FileNotFoundError(f"No recording found at {path}")
    return await process_audio(audio, title=title, provider=provider, stt=stt)


def save_notes_markdown(notes: MeetingNotes, out_dir: str | Path | None = None,
                        filename: str | None = None) -> Path:
    """Write the notes as markdown. Returns the file path."""
    folder = Path(out_dir).expanduser() if out_dir else _notes_dir()
    folder.mkdir(parents=True, exist_ok=True)
    stamp = datetime.datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    name = filename or f"meeting-notes-{stamp}.md"
    target = folder / name
    target.write_text(to_markdown(notes) + "\n", encoding="utf-8")
    return target


def store_notes(notes: MeetingNotes, store=None) -> int | None:
    """Store notes in the existing memory store (notes table).

    Empty results are not stored: there is nothing to find later.
    Returns the note id, or None when nothing was stored.
    """
    if notes.empty:
        return None
    from app.memory.store import MemoryStore
    memory = store or MemoryStore()
    summary = "; ".join(notes.decisions[:3])
    content = to_markdown(notes)
    return memory.add_note(title=notes.title, content=content, tags="meeting")


async def run_cli(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="app.meetings.notes",
                                     description="Transcribe a meeting recording and write structured notes.")
    parser.add_argument("recording", help="Audio file, transcript .txt file, or record_meeting folder")
    parser.add_argument("--title", default=None, help="Title for the notes")
    parser.add_argument("--out-dir", default=None, help="Directory to save notes.md in")
    parser.add_argument("--no-store", action="store_true", help="Do not store the notes in memory")
    parser.add_argument("--use-ai", action="store_true",
                        help="Refine notes with the AI router (grounded against the transcript)")
    args = parser.parse_args(argv)

    provider = None
    if args.use_ai:
        from app.ai.router import get_router
        provider = get_router()
    try:
        notes, _transcript = await process_recording(args.recording, title=args.title, provider=provider)
    except FileNotFoundError as e:
        print(str(e))
        return 1
    path = save_notes_markdown(notes, out_dir=args.out_dir)
    note_id = None if args.no_store else store_notes(notes)
    print(to_markdown(notes))
    print("")
    print(f"Saved to {path}")
    if note_id is not None:
        print(f"Stored in memory as note {note_id}.")
    elif notes.empty:
        print("Not stored in memory: the transcript was empty or too short.")
    return 0


def main() -> None:
    raise SystemExit(asyncio.run(run_cli()))


if __name__ == "__main__":
    main()
