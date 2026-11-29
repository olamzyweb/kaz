"""Speech-to-Text — local Whisper (faster-whisper first).

The model loads lazily, can be warmed in the background while the user is still speaking,
runs off the event loop, and unloads itself after a period of inactivity to free RAM.
"""
from __future__ import annotations
import asyncio
import os
import shutil
import subprocess
import threading
import time
from pathlib import Path

def _trim_trailing_silence(wav_path: str) -> str:
    import wave, struct
    try:
        with wave.open(wav_path, "rb") as f:
            params = f.getparams()
            frames = f.readframes(f.getnframes())

        sample_width = params.sampwidth
        n_channels = params.nchannels
        rate = params.framerate
        frame_size = sample_width * n_channels
        chunk_samples = int(rate * 0.05)
        chunk_bytes = chunk_samples * frame_size

        threshold = 100
        last_speech_byte = len(frames)
        for i in range(len(frames) - chunk_bytes, 0, -chunk_bytes):
            chunk = frames[i : i + chunk_bytes]
            samples = struct.unpack(f"<{len(chunk)//2}h", chunk)
            max_amp = max(abs(s) for s in samples) if samples else 0
            if max_amp > threshold:
                last_speech_byte = min(len(frames), i + chunk_bytes + int(rate * 0.25 * frame_size))
                break

        trimmed = frames[:last_speech_byte]
        out_path = wav_path + ".trimmed.wav"
        with wave.open(out_path, "wb") as f:
            f.setparams(params)
            f.writeframes(trimmed)
        return out_path
    except Exception:
        return wav_path

STT_PROMPT = "KAZ AI assistant. Take a screenshot. Read my screen. Print screen. Spotify, Brave, hibernate, suspend, weather, email, timer, alarm, reminder, naira."

class SpeechRecognizer:
    def __init__(self, model: str | None = None, language: str | None = None, cpu_threads: int | None = None,
                 beam_size: int | None = None):
        from app.core.config import get_config
        cfg = get_config()
        self.model = model or cfg.get("speech.stt.model", "small")
        self.language = language or cfg.get("speech.stt.language", "en")
        self.cpu_threads = cpu_threads or cfg.get("speech.stt.stt_threads", 2)
        self.beam_size = beam_size or cfg.get("speech.stt.beam_size", 1)
        self.provider = cfg.get("speech.stt.provider", "local")
        self.groq_model = cfg.get("speech.stt.groq_model", "whisper-large-v3-turbo")
        self.groq_timeout = float(cfg.get("speech.stt.groq_timeout", 6))
        self._cloud_ok = bool(cfg.get("privacy.cloud_ai", False))
        self._groq_down_until = 0.0
        self._whisper = None
        self._faster_model = None
        self._lock = threading.Lock()
        self.last_used = time.monotonic()

    # ---- lifecycle ----
    @property
    def loaded(self) -> bool:
        return self._faster_model is not None

    def _load_faster(self):
        with self._lock:
            if self._faster_model is not None:
                return self._faster_model
            from faster_whisper import WhisperModel
            try:
                self._faster_model = WhisperModel(self.model, device="cpu", compute_type="int8", cpu_threads=self.cpu_threads)
            except Exception:
                self._faster_model = WhisperModel(self.model, device="cpu", compute_type="float32", cpu_threads=self.cpu_threads)
            return self._faster_model

    def _groq_active(self) -> bool:
        import os
        return (self.provider == "groq" and self._cloud_ok and bool(os.getenv("GROQ_API_KEY"))
                and time.monotonic() >= self._groq_down_until)

    async def _transcribe_groq(self, audio_path: str) -> str | None:
        """Groq-hosted Whisper. None = unavailable (caller falls back to the local model)."""
        import os
        import httpx
        try:
            async with httpx.AsyncClient(timeout=httpx.Timeout(connect=3.0, read=self.groq_timeout, write=10.0, pool=3.0)) as c:
                name = os.path.basename(audio_path)
                mime = {"wav": "audio/wav", "m4a": "audio/mp4", "mp4": "audio/mp4", "webm": "audio/webm", "ogg": "audio/ogg",
                        "mp3": "audio/mpeg"}.get(name.rsplit(".", 1)[-1].lower(), "application/octet-stream")
                with open(audio_path, "rb") as f:
                    r = await c.post(
                        "https://api.groq.com/openai/v1/audio/transcriptions",
                        headers={"Authorization": f"Bearer {os.environ['GROQ_API_KEY']}"},
                        data={"model": self.groq_model, "language": self.language, "temperature": "0",
                              "response_format": "json", "prompt": STT_PROMPT},
                        files={"file": (name, f, mime)})
            if r.status_code >= 400:
                raise RuntimeError(f"HTTP {r.status_code}")
            return (r.json().get("text") or "").strip()
        except Exception as e:
            import logging
            logging.getLogger("kaz-ai.stt").warning("Groq STT failed (%s); using local Whisper for 60 s", type(e).__name__)
            self._groq_down_until = time.monotonic() + 60
            return None

    async def warm(self):
        """Load the model in a worker thread (call while the user is speaking to hide load time)."""
        self.last_used = time.monotonic()
        if self._groq_active():
            return  # cloud is primary: don't spend RAM on the local model until it is needed as a fallback
        try:
            await asyncio.to_thread(self._load_faster)
        except Exception:
            pass

    def unload_if_idle(self, idle_seconds: float) -> bool:
        if self._faster_model is not None and time.monotonic() - self.last_used > idle_seconds:
            with self._lock:
                self._faster_model = None
            import gc
            gc.collect()
            return True
        return False

    # ---- transcription ----
    def _transcribe_blocking(self, audio_path: str) -> str:
        try:
            model = self._load_faster()
            segments, _ = model.transcribe(
                audio_path,
                language=self.language,
                beam_size=self.beam_size,
                vad_filter=False,
                initial_prompt=STT_PROMPT,
                condition_on_previous_text=False,
            )
            return " ".join(s.text for s in segments).strip()
        except ImportError:
            pass
        except Exception as e:
            return f"[STT error faster-whisper: {e}]"

        try:
            import whisper  # openai-whisper
            if self._whisper is None:
                self._whisper = whisper.load_model(self.model)
            return self._whisper.transcribe(audio_path, language=self.language).get("text", "").strip()
        except ImportError:
            pass
        except Exception as e:
            return f"[STT error whisper: {e}]"

        if shutil.which("whisper"):
            try:
                subprocess.run(["whisper", audio_path, "--model", self.model, "--language", self.language,
                                "--output_format", "txt"], check=False, capture_output=True)
                txt_path = audio_path + ".txt"
                if Path(txt_path).exists():
                    return Path(txt_path).read_text().strip()
            except Exception as e:
                return f"[STT error cli: {e}]"

        return "[STT unavailable: install faster-whisper; ffmpeg is present]"

    async def transcribe(self, audio_path: str | Path) -> str:
        self.last_used = time.monotonic()
        try:
            path = str(audio_path)
            if path.lower().endswith(".wav"):
                path = await asyncio.to_thread(_trim_trailing_silence, path)
            if self._groq_active():
                text = await self._transcribe_groq(path)
                if text is not None:
                    return text
            return await asyncio.to_thread(self._transcribe_blocking, path)
        finally:
            self.last_used = time.monotonic()

    async def start_recording(self):
        pass

    async def stop_recording(self):
        pass
