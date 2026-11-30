"""CLI: record a voice note and turn it into a task.

Usage:
    python -m app.voicenotes.capture
    python -m app.voicenotes.capture --text "remind me to push the release tomorrow at 5pm"
    python -m app.voicenotes.capture --text "buy milk" --max-duration 20
"""
from __future__ import annotations

import argparse
import asyncio
import sys

from app.voicenotes.service import VoiceNoteService


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Record a voice note and create a task from it.")
    parser.add_argument("--text", help="Use this text instead of recording (no microphone needed).")
    parser.add_argument("--max-duration", type=float, default=None, help="Max recording seconds.")
    parser.add_argument("--output", default="/tmp/kaz-ai-voice-note.wav", help="Where to save the recording.")
    return parser


async def _run(args: argparse.Namespace) -> dict:
    service = VoiceNoteService()
    if args.text:
        return service.from_text(args.text)
    return await service.capture(max_duration=args.max_duration, output_path=args.output)


def main(argv=None) -> int:
    args = _build_parser().parse_args(argv)
    try:
        task = asyncio.run(_run(args))
    except (ValueError, RuntimeError) as e:
        print(f"Voice note failed: {e}", file=sys.stderr)
        return 1
    due = task["due_at"] or "no due date"
    print(f"Task #{task['id']}: {task['title']} (Due: {due})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
