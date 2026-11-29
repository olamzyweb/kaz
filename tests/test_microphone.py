"""Tests for Microphone module."""
import pytest
from app.audio.microphone import Microphone, MicInfo

def test_microphone_init():
    mic = Microphone()
    assert not mic.recording

def test_list_sources():
    mic = Microphone()
    sources = mic.list_sources()
    assert isinstance(sources, list)

@pytest.mark.asyncio
async def test_check_available():
    mic = Microphone()
    avail, msg = await mic.check_available()
    assert isinstance(avail, bool)
    assert isinstance(msg, str)
