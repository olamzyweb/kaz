"""Tests for optional WakeWordListener."""
from __future__ import annotations

import sys
import types
import numpy as np

from app.audio.wake_word import WakeWordListener


def test_is_available_false_when_dependencies_missing(monkeypatch):
    monkeypatch.setitem(sys.modules, "openwakeword", None)
    monkeypatch.setitem(sys.modules, "sounddevice", None)
    assert WakeWordListener.is_available() is False


def test_is_available_true_when_dependencies_present(monkeypatch):
    monkeypatch.setitem(sys.modules, "openwakeword", types.ModuleType("openwakeword"))
    monkeypatch.setitem(sys.modules, "sounddevice", types.ModuleType("sounddevice"))
    assert WakeWordListener.is_available() is True


def test_start_degrades_gracefully_when_unavailable(monkeypatch):
    monkeypatch.setitem(sys.modules, "openwakeword", None)
    monkeypatch.setitem(sys.modules, "sounddevice", None)
    hits = []
    listener = WakeWordListener(on_wake=lambda label, score: hits.append((label, score)))

    assert listener.start() is False
    assert listener.is_running is False
    assert listener.process_frame(np.zeros(1280, dtype=np.int16)) is None
    assert hits == []


def test_process_frame_triggers_callback_with_mock_detector():
    hits = []
    frame_bytes = np.ones(1280, dtype=np.int16).tobytes()

    def mock_detector(audio: np.ndarray) -> dict[str, float]:
        assert audio.dtype == np.int16
        assert audio.size == 1280
        return {"hey_kaz": 0.85}

    listener = WakeWordListener(
        on_wake=lambda label, score: hits.append((label, score)),
        threshold=0.5,
        detector=mock_detector,
    )

    result = listener.process_frame(frame_bytes)
    assert result == ("hey_kaz", 0.85)
    assert hits == [("hey_kaz", 0.85)]


def test_process_frame_ignores_below_threshold_and_supports_zero_arg_callback():
    called = 0

    def on_wake() -> None:
        nonlocal called
        called += 1

    scores = iter([0.2, 0.75])
    listener = WakeWordListener(
        on_wake=on_wake,
        model_name="hey_kaz",
        threshold=0.6,
        detector=lambda _audio: next(scores),
    )

    frame = np.zeros(1280, dtype=np.int16)
    assert listener.process_frame(frame) is None
    assert called == 0

    assert listener.process_frame(frame) == ("hey_kaz", 0.75)
    assert called == 1


def test_cooldown_debouncing_prevents_double_trigger():
    now = 100.0
    hits = []

    listener = WakeWordListener(
        on_wake=lambda label, score: hits.append((label, score)),
        threshold=0.5,
        cooldown_seconds=2.5,
        detector=lambda _audio: {"hey_kaz": 0.9},
        clock=lambda: now,
    )
    frame = np.zeros(1280, dtype=np.int16)

    assert listener.process_frame(frame) == ("hey_kaz", 0.9)
    now = 101.0
    assert listener.process_frame(frame) is None
    now = 102.4
    assert listener.process_frame(frame) is None
    now = 102.5
    assert listener.process_frame(frame) == ("hey_kaz", 0.9)

    assert len(hits) == 2
