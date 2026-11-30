"""Tests for ContactStore and contact/follow-up tools."""
import asyncio
import pytest
from app.memory.contacts import ContactStore
from app.tools import contacts as contact_tools


def test_contact_store_upsert_and_find():
    store = ContactStore(db_path=":memory:")
    cid = store.upsert_contact("Ada Lovelace", email="ada@example.com", phone="555-0100", notes="Analytical engine")
    assert cid > 0

    # Upsert by name updates fields without losing existing ones
    cid2 = store.upsert_contact("Ada Lovelace", notes="Updated notes", last_contacted_at="2026-11-30T01:00:00Z")
    assert cid2 == cid

    by_name = store.find_contact("Ada")
    assert len(by_name) == 1
    assert by_name[0]["email"] == "ada@example.com"
    assert by_name[0]["phone"] == "555-0100"
    assert by_name[0]["notes"] == "Updated notes"
    assert by_name[0]["last_contacted_at"] == "2026-11-30T01:00:00Z"

    by_email = store.find_contact("ada@example.com")
    assert len(by_email) == 1
    assert by_email[0]["id"] == cid

    all_contacts = store.find_contact("")
    assert len(all_contacts) == 1


def test_contact_store_followups():
    store = ContactStore(db_path=":memory:")
    cid = store.upsert_contact("Grace Hopper", email="grace@example.com")

    fid1 = store.add_followup(cid, "Send compiler notes", due_at="2026-12-01T10:00:00Z")
    fid2 = store.add_followup(cid, "Review COBOL spec")
    assert fid1 > 0 and fid2 > fid1

    pending = store.list_followups()
    assert len(pending) == 2
    assert pending[0]["id"] == fid1
    assert pending[0]["contact_name"] == "Grace Hopper"

    assert store.complete_followup(fid1) is True
    assert store.complete_followup(9999) is False

    remaining = store.list_followups()
    assert len(remaining) == 1
    assert remaining[0]["id"] == fid2

    all_items = store.list_followups(include_completed=True, contact_id=cid)
    assert len(all_items) == 2

    with pytest.raises(ValueError):
        store.add_followup(9999, "Invalid contact")


def test_contact_tools(monkeypatch):
    mem_store = ContactStore(db_path=":memory:")
    monkeypatch.setattr(contact_tools, "store", mem_store)

    ok, msg = asyncio.run(
        contact_tools.save_contact(
            contact_tools.SaveContactArgs(name="Alan Turing", email="alan@bletchley.org", notes="Crypto")
        )
    )
    assert ok is True
    assert "Alan Turing" in msg

    ok, msg = asyncio.run(contact_tools.find_contact_tool(contact_tools.FindContactArgs(query="Alan")))
    assert ok is True
    assert "alan@bletchley.org" in msg

    ok, msg = asyncio.run(
        contact_tools.schedule_followup(
            contact_tools.ScheduleFollowupArgs(contact_name="Alan Turing", topic="Check Enigma paper", due_at="2026-12-05")
        )
    )
    assert ok is True
    assert "Follow-up scheduled" in msg

    ok, msg = asyncio.run(contact_tools.list_followups_tool(contact_tools.ListFollowupsArgs()))
    assert ok is True
    assert "Check Enigma paper" in msg

    ok, msg = asyncio.run(contact_tools.complete_followup_tool(contact_tools.CompleteFollowupArgs(followup_id=1)))
    assert ok is True
    assert "Completed follow-up 1" in msg

    ok, msg = asyncio.run(contact_tools.complete_followup_tool(contact_tools.CompleteFollowupArgs(followup_id=999)))
    assert ok is False
