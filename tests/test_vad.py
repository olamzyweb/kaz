"""Tests for Silero VAD engine and VADSegmenter."""
import pytest
import numpy as np
from app.audio.vad import SileroVAD, VADSegmenter

def test_silero_vad_initialization():
    vad = SileroVAD()
    assert vad.threshold == 0.35
    assert vad.model_path.exists()

def test_silero_vad_silence_chunk():
    vad = SileroVAD()
    silence = np.zeros(512, dtype=np.int16).tobytes()
    prob = vad.process_chunk(silence)
    assert prob < 0.1
    assert not vad.is_speech(silence)

def test_silero_vad_segmenter_silence():
    segmenter = VADSegmenter()
    silence_frame = np.zeros(512, dtype=np.int16).tobytes()
    state, prob = segmenter.push_frame(silence_frame)
    assert state == "silence"
    assert prob < 0.1
