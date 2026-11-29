from app.main import _pick_candidate

CANDIDATES = ["Lil Ricch 4kt", "Lil Sis", "Lil Skibo", "Mrs Lilian"]

def test_ordinal_word_picks_by_position():
    assert _pick_candidate("the second one", CANDIDATES) == "Lil Sis"
    assert _pick_candidate("first", CANDIDATES) == "Lil Ricch 4kt"
    assert _pick_candidate("third please", CANDIDATES) == "Lil Skibo"

def test_bare_number_picks_by_position():
    assert _pick_candidate("2", CANDIDATES) == "Lil Sis"

def test_naming_one_of_the_candidates_picks_it():
    assert _pick_candidate("lilian", CANDIDATES) == "Mrs Lilian"

def test_unrelated_reply_picks_nothing():
    assert _pick_candidate("what's the weather like", CANDIDATES) is None

def test_ambiguous_partial_name_picks_nothing():
    # "lil" is a substring of three different candidates: too ambiguous to guess, must not silently pick one
    assert _pick_candidate("lil", CANDIDATES) is None

import asyncio
from unittest import mock
import app.main as main_mod

class _FakeOverlay:
    def update(self, *a, **k): pass

class _FakeTTS:
    async def speak(self, *a, **k): pass
    async def speak_sentences(self, *a, **k): pass

class _FakeReg:
    def __init__(self, response):
        self.response = response
        self.calls = []
    async def call(self, tool, arguments, confirmed=False):
        self.calls.append((tool, dict(arguments), confirmed))
        return self.response

def test_pending_whatsapp_resolves_to_confirmation_with_right_recipient():
    """End-to-end plumbing, no browser: KAZ offered candidates for a send; the user picks "the second one";
    that must re-call send_whatsapp_message with the EXACT candidate name, and surface the confirmation step."""
    main_mod._pending_whatsapp = {
        "tool": "send_whatsapp_message",
        "arguments": {"message": "hi"},
        "candidates": ["Lil Ricch 4kt", "Lil Sis", "Lil Skibo"],
    }
    reg = _FakeReg({"needs_confirmation": True, "tool": "send_whatsapp_message",
                     "arguments": {"recipient": "Lil Sis", "message": "hi"}, "description": "..."})
    reply = asyncio.run(main_mod._resolve_pending_whatsapp("the second one", _FakeOverlay(), _FakeTTS(), reg))
    assert reg.calls == [("send_whatsapp_message", {"recipient": "Lil Sis", "message": "hi"}, False)]
    assert "Lil Sis" in reply and "send whatsapp message" in reply
    assert main_mod._pending_whatsapp is None   # consumed, not left dangling

def test_unrelated_reply_drops_the_pending_offer_without_calling_anything():
    main_mod._pending_whatsapp = {"tool": "send_whatsapp_message", "arguments": {"message": "hi"},
                                   "candidates": ["Lil Ricch 4kt", "Lil Sis"]}
    reg = _FakeReg({})
    reply = asyncio.run(main_mod._resolve_pending_whatsapp("what's the weather", _FakeOverlay(), _FakeTTS(), reg))
    assert reply is None
    assert reg.calls == []
    assert main_mod._pending_whatsapp is None
