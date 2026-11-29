import math
import struct
import wave
import numpy as np
from app.audio import levels

def test_rms_to_level_scale():
    assert levels.rms_to_level(0.0) == 0.0
    assert levels.rms_to_level(0.0005) == 0.0                 # about -66 dBFS: room noise stays flat
    quiet, speech, loud = (levels.rms_to_level(r) for r in (0.005, 0.05, 0.3))
    assert 0.0 < quiet < speech < loud <= 1.0
    assert levels.rms_to_level(1.0) == 1.0

def test_pcm16_level_follows_loudness():
    t = np.arange(512) / 16000
    soft = (np.sin(2 * math.pi * 220 * t) * 800).astype(np.int16).tobytes()
    loud = (np.sin(2 * math.pi * 220 * t) * 12000).astype(np.int16).tobytes()
    assert levels.pcm16_level(b"\x00\x00" * 512) == 0.0
    assert levels.pcm16_level(soft) < levels.pcm16_level(loud)

def test_envelope_matches_what_will_be_played(tmp_path):
    """First half loud tone, second half silence: the envelope must be high, then flat."""
    rate = 22050
    t = np.arange(rate) / rate
    audio = np.concatenate([(np.sin(2 * math.pi * 300 * t) * 14000).astype(np.int16), np.zeros(rate, dtype=np.int16)])
    path = tmp_path / "reply.wav"
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(rate); w.writeframes(audio.tobytes())
    env = levels.envelope_from_wav(str(path), step_ms=40)
    assert abs(len(env) - 50) <= 1                              # 2 s at 40 ms steps
    assert min(env[:20]) > 0.6 and max(env[30:]) == 0.0

def test_envelope_bad_file_is_empty(tmp_path):
    (tmp_path / "x.wav").write_bytes(b"not a wav")
    assert levels.envelope_from_wav(str(tmp_path / "x.wav")) == []


def test_mic_meter_noise_flat_and_quiet_mic_still_fills_the_scale():
    meter = levels.MicMeter()
    t = np.arange(512) / 16000
    def tone(db):   # a 220 Hz tone with the given RMS in dBFS
        amp = (10 ** (db / 20)) * math.sqrt(2)
        return (np.sin(2 * math.pi * 220 * t) * amp * 32768).astype(np.int16).tobytes()
    assert meter.level(tone(-63)) == 0.0                      # this laptop's quiet-room noise floor
    quiet_speech = [meter.level(tone(-40)) for _ in range(5)]  # a mic set low: speech peaks at only -40 dBFS
    assert max(quiet_speech) > 0.85                            # ...still reaches the top of the display
    assert meter.level(tone(-52)) < meter.level(tone(-40))     # and louder is still louder

def test_mic_meter_scale_follows_loud_peaks_then_relaxes():
    meter = levels.MicMeter()
    t = np.arange(512) / 16000
    def tone(db):
        return (np.sin(2 * math.pi * 220 * t) * (10 ** (db / 20)) * math.sqrt(2) * 32768).astype(np.int16).tobytes()
    meter.level(tone(-15))                                     # a loud burst raises the top of the scale
    assert meter.level(tone(-40)) < 0.6
    for _ in range(300):                                       # ~10 s later the scale has relaxed
        meter.level(b"\x00\x00" * 512)
    assert meter.level(tone(-40)) > 0.85
