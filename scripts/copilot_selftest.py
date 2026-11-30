"""Self-test for the Interview Copilot. Mock provider only, no network, no keys.

Feeds a fake transcript chunk through the session and asserts an answer is
produced and appears first in the response feed.
"""
from __future__ import annotations
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.copilot.answer import CopilotAnswerer, MockProvider
from app.copilot.session import CopilotSession
from app.copilot.store import CopilotStore


class FakeCapture:
    def stop(self):
        pass

    async def capture_chunk_async(self):
        return Path("/tmp/copilot-selftest.wav")


class FakeTranscriber:
    def status(self):
        return "mock transcription ready"

    async def transcribe_chunk(self, path):
        return "How would you prevent duplicate payments in a checkout flow?"


async def main() -> int:
    session = CopilotSession(
        capture=FakeCapture(),
        transcriber=FakeTranscriber(),
        answerer=CopilotAnswerer(provider=MockProvider(
            "Use an idempotency key, disable the submit button, and show the same "
            "confirmation for a retry.")),
        store=CopilotStore())
    answered = await session.process_chunk(Path("/tmp/copilot-selftest.wav"))
    feed = session.store.feed()
    checks = [
        ("answer produced", answered is True),
        ("one answer in feed", len(feed) == 1),
        ("answer is first in feed", bool(feed) and "idempotency key" in feed[0].answer),
        ("question stored", bool(feed) and "duplicate payments" in feed[0].question),
        ("reading marker set", session.store.reading_id == (feed[0].qid if feed else None)),
        ("transcript stored", len(session.store.transcript()) == 1),
    ]
    failed = False
    for name, ok in checks:
        print(f"{'PASS' if ok else 'FAIL'}: {name}")
        failed = failed or not ok
    print("SELF-TEST PASS" if not failed else "SELF-TEST FAIL")
    return 0 if not failed else 1


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
