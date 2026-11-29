"""Real audio levels for the HUD waveform: microphone frames while you speak, the reply's audio while KAZ speaks."""
from __future__ import annotations
import asyncio
import math
import wave

import numpy as np

STEP_MS = 40

def rms_to_level(rms: float) -> float:
    """RMS (0..1 of full scale) -> 0..1 meter value on a dB scale: -55 dBFS = 0 (room noise), -12 dBFS = 1 (loud speech)."""
    if rms <= 1e-5:
        return 0.0
    return max(0.0, min(1.0, (20 * math.log10(rms) + 55) / 43))

def pcm16_level(frame: bytes) -> float:
    """Level of a block of 16-bit little-endian mono PCM."""
    if len(frame) < 2:
        return 0.0
    x = np.frombuffer(frame, dtype=np.int16).astype(np.float32) / 32768.0
    return rms_to_level(float(np.sqrt(np.mean(x * x))))

class MicMeter:
    """Microphone meter with auto-scaling: room noise stays at 0, and the top of the scale follows the loudest recent
    speech (decaying slowly), so a quiet microphone still fills the waveform and a loud one doesn't pin it."""
    def __init__(self, floor_db: float = -56.0, min_top_db: float = -38.0, decay_db_per_s: float = 3.0):
        self.floor, self.min_top, self.decay = floor_db, min_top_db, decay_db_per_s
        self.peak = min_top_db

    def level(self, frame: bytes, dt: float = 0.032) -> float:
        if len(frame) < 2:
            return 0.0
        x = np.frombuffer(frame, dtype=np.int16).astype(np.float32) / 32768.0
        rms = float(np.sqrt(np.mean(x * x)))
        db = 20 * math.log10(rms) if rms > 1e-5 else -100.0
        self.peak = max(db, self.peak - self.decay * dt)
        top = max(self.peak, self.min_top)
        return max(0.0, min(1.0, (db - self.floor) / (top - self.floor)))

def envelope_from_wav(path: str, step_ms: int = STEP_MS) -> list[float]:
    """Loudness over time of a WAV file, one value per step: what the speaker will actually play."""
    try:
        with wave.open(path, "rb") as w:
            rate, channels, width = w.getframerate(), w.getnchannels(), w.getsampwidth()
            raw = w.readframes(w.getnframes())
        if width != 2:
            return []
        x = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
        if channels > 1:
            x = x[: len(x) // channels * channels].reshape(-1, channels).mean(axis=1)
        step = max(1, int(rate * step_ms / 1000))
        out = []
        for i in range(0, len(x), step):
            chunk = x[i:i + step]
            out.append(rms_to_level(float(np.sqrt(np.mean(chunk * chunk)))) if len(chunk) else 0.0)
        return out
    except Exception:
        return []

async def stream_levels(envelope: list[float], step_ms: int = STEP_MS, delay_s: float = 0.12) -> None:
    """Send the envelope to the HUD in real time (aligned to when the audio starts playing), ending on silence."""
    from app.ui.bridge import send_level
    try:
        await asyncio.sleep(delay_s)  # player start-up latency
        loop = asyncio.get_running_loop()
        t0 = loop.time()
        for i, v in enumerate(envelope):
            wait = t0 + i * step_ms / 1000 - loop.time()
            if wait > 0:
                await asyncio.sleep(wait)
            send_level(v)
    finally:
        send_level(0.0)
