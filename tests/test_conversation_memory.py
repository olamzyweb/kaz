"""Tests for ConversationManager, MemoryStore, and SkillRegistry."""
import pytest
from app.memory.store import MemoryStore
from app.ai.conversation import ConversationManager
from app.skills.registry import get_skill_registry

def test_memory_store():
    store = MemoryStore(db_path=":memory:")
    mem_id = store.add_memory("TMB's main project is TMB Store", category="projects", importance=2)
    assert mem_id > 0

    mems = store.search_memories("TMB Store")
    assert len(mems) > 0
    assert "TMB Store" in mems[0]["content"]

    note_id = store.add_note("Campus Delivery App", "Must support offline ordering over campus local network")
    assert note_id > 0
    notes = store.search_notes("Campus Delivery")
    assert len(notes) > 0
    assert "offline ordering" in notes[0]["content"]

def test_conversation_manager():
    mgr = ConversationManager()
    mgr.add_message("user", "I'm working on the campus delivery app project")
    assert "campus delivery" in mgr.active_topic.lower()

    assert mgr.is_no_response_needed("") is True
    assert mgr.is_no_response_needed("um") is True
    assert mgr.is_no_response_needed("Open Spotify and play music") is False

    ctx = mgr.build_prompt_context("How should I handle offline orders?", active_app="VS Code", window_title="app.tsx")
    assert "campus delivery" in ctx.lower()
    assert "VS Code" in ctx

def test_skill_registry():
    reg = get_skill_registry()
    schemas = reg.get_schemas_for_intent("Play some music on Spotify")
    names = [s["name"] for s in schemas]
    assert "play_spotify" in names
