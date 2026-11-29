"""Tests for diagnostic helper functions."""
import pytest
import os
from app.audio.diagnostics import create_synthetic_speech_wav, run_status_display

@pytest.mark.asyncio
async def test_create_synthetic_speech_wav():
    path = create_synthetic_speech_wav("/tmp/test_syn.wav", duration_sec=1.0)
    assert os.path.exists(path)
    assert os.path.getsize(path) > 1000

@pytest.mark.asyncio
async def test_run_status_display():
    # Should run without error
    await run_status_display()
