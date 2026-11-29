"""Silero VAD (ONNX) — Ultra-lightweight Voice Activity Detection engine.

Processes 16kHz mono audio in 30ms-100ms chunks with sub-millisecond CPU latency.
Prevents heavy STT models from running during silence.
"""
from __future__ import annotations
import os
import urllib.request
import numpy as np
from pathlib import Path
from typing import Optional, Tuple

import onnxruntime as ort

MODEL_URL = "https://github.com/snakers4/silero-vad/raw/master/src/silero_vad/data/silero_vad.onnx"
DEFAULT_MODEL_PATH = Path(__file__).parent.parent.parent / "assets" / "silero_vad.onnx"
CACHE_MODEL_PATH = Path.home() / ".cache" / "kaz-ai" / "silero_vad.onnx"

class SileroVAD:
    def __init__(
        self,
        model_path: Optional[str | Path] = None,
        threshold: float = 0.35,
        min_speech_ms: int = 250,
        min_silence_ms: int = 650,
        speech_pad_ms: int = 250,
        sample_rate: int = 16000,
    ):
        self.threshold = threshold
        self.min_speech_ms = min_speech_ms
        self.min_silence_ms = min_silence_ms
        self.speech_pad_ms = speech_pad_ms
        self.sample_rate = sample_rate

        self.model_path = self._resolve_model_path(model_path)
        self._session = ort.InferenceSession(
            str(self.model_path),
            providers=["CPUExecutionProvider"],
            sess_options=self._get_sess_options(),
        )
        self.reset_state()

    def _get_sess_options(self) -> ort.SessionOptions:
        opts = ort.SessionOptions()
        opts.intra_op_num_threads = 1
        opts.inter_op_num_threads = 1
        opts.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL
        return opts

    def _resolve_model_path(self, user_path: Optional[str | Path]) -> Path:
        if user_path and Path(user_path).exists():
            return Path(user_path)
        if DEFAULT_MODEL_PATH.exists():
            return DEFAULT_MODEL_PATH
        if CACHE_MODEL_PATH.exists():
            return CACHE_MODEL_PATH

        # Auto-download model to cache
        CACHE_MODEL_PATH.parent.mkdir(parents=True, exist_ok=True)
        try:
            urllib.request.urlretrieve(MODEL_URL, str(CACHE_MODEL_PATH))
            return CACHE_MODEL_PATH
        except Exception as e:
            raise RuntimeError(f"Failed to download Silero VAD model: {e}") from e

    # Silero v5 needs the previous 64 samples prepended to every 512-sample frame (16 kHz);
    # without this context the model outputs ~0 for all audio.
    CONTEXT_SAMPLES = 64

    def reset_state(self):
        self._state = np.zeros((2, 1, 128), dtype=np.float32)
        self._context = np.zeros((1, self.CONTEXT_SAMPLES), dtype=np.float32)

    def process_chunk(self, audio_data: bytes | np.ndarray) -> float:
        """Process audio chunk (16kHz mono). Returns speech probability [0.0, 1.0]."""
        if isinstance(audio_data, bytes):
            # 16-bit signed PCM to float32 normalized [-1.0, 1.0]
            samples = np.frombuffer(audio_data, dtype=np.int16).astype(np.float32) / 32768.0
        else:
            samples = audio_data.astype(np.float32)

        if len(samples) == 0:
            return 0.0

        # Ensure batch dimension
        if samples.ndim == 1:
            samples = np.expand_dims(samples, axis=0)

        sr_tensor = np.array(self.sample_rate, dtype=np.int64)
        model_input = np.concatenate([self._context, samples], axis=1)

        try:
            out, self._state = self._session.run(
                None,
                {"input": model_input, "state": self._state, "sr": sr_tensor},
            )
            self._context = model_input[:, -self.CONTEXT_SAMPLES:]
            prob = float(out[0][0])
            return prob
        except Exception:
            return 0.0

    def is_speech(self, audio_data: bytes | np.ndarray) -> bool:
        return self.process_chunk(audio_data) >= self.threshold


class VADSegmenter:
    """Buffers stream audio and detects speech turn start / end bounds."""

    def __init__(self, vad: Optional[SileroVAD] = None):
        self.vad = vad or SileroVAD()
        self.reset()

    def reset(self):
        self.vad.reset_state()
        self.triggered = False
        self.speech_samples = 0
        self.silence_samples = 0
        self.buffered_audio = bytearray()
        self.speech_audio = bytearray()

    def push_frame(self, frame_bytes: bytes) -> Tuple[str, float]:
        """Push 16kHz PCM 16-bit mono frame (e.g. 512 samples = 1024 bytes).

        Returns state: 'silence', 'speech_start', 'speech_continue', or 'speech_end'.
        """
        prob = self.vad.process_chunk(frame_bytes)
        num_samples = len(frame_bytes) // 2
        is_speech = prob >= self.vad.threshold

        if is_speech:
            self.speech_samples += num_samples
            self.silence_samples = 0
            if not self.triggered:
                if (self.speech_samples / self.vad.sample_rate * 1000) >= self.vad.min_speech_ms:
                    self.triggered = True
                    self.speech_audio.extend(self.buffered_audio)
                    self.speech_audio.extend(frame_bytes)
                    self.buffered_audio.clear()
                    return "speech_start", prob
                else:
                    self.buffered_audio.extend(frame_bytes)
                    return "silence", prob
            else:
                self.speech_audio.extend(frame_bytes)
                return "speech_continue", prob
        else:
            self.silence_samples += num_samples
            if self.triggered:
                self.speech_audio.extend(frame_bytes)
                silence_ms = (self.silence_samples / self.vad.sample_rate) * 1000
                if silence_ms >= self.vad.min_silence_ms:
                    self.triggered = False
                    return "speech_end", prob
                return "speech_continue", prob
            else:
                self.speech_samples = 0
                # Maintain circular buffer of pad length
                max_pad_bytes = int(self.vad.sample_rate * (self.vad.speech_pad_ms / 1000.0)) * 2
                self.buffered_audio.extend(frame_bytes)
                if len(self.buffered_audio) > max_pad_bytes:
                    self.buffered_audio = self.buffered_audio[-max_pad_bytes:]
                return "silence", prob
