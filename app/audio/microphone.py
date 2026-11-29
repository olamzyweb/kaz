"""Microphone handling — PipeWire/Pulse compatible streaming audio capture with Silero VAD gating."""
from __future__ import annotations
import os
import wave
import asyncio
import shutil
import subprocess
from dataclasses import dataclass
from typing import Optional, Tuple
from app.audio.vad import VADSegmenter, SileroVAD

@dataclass
class MicInfo:
    name: str
    is_default: bool
    state: str

class Microphone:
    def __init__(self):
        self.recording = False

    def list_sources(self) -> list[MicInfo]:
        """Use pactl to list sources."""
        try:
            out = subprocess.check_output(["pactl", "list", "sources", "short"], text=True)
            lines = out.strip().splitlines()
            infos = []
            for line in lines:
                parts = line.split()
                if len(parts) >= 2:
                    name = parts[1]
                    infos.append(MicInfo(name=name, is_default=False, state="unknown"))
            return infos
        except Exception:
            return []

    def default_source(self) -> Optional[str]:
        try:
            out = subprocess.check_output(["pactl", "get-default-source"], text=True).strip()
            return out if out else None
        except Exception:
            try:
                out = subprocess.check_output(["pactl", "info"], text=True)
                for line in out.splitlines():
                    if "Default Source" in line:
                        return line.split(":", 1)[1].strip()
            except Exception:
                pass
            return None

    async def check_available(self) -> tuple[bool, str]:
        src = self.default_source()
        if not src:
            return False, "No default microphone found. Check PipeWire/WirePlumber."
        if shutil.which("arecord"):
            try:
                out = subprocess.check_output(["arecord", "-l"], text=True)
                if "card" not in out.lower():
                    return False, "No capture hardware devices found (arecord -l empty)."
            except Exception as e:
                return False, f"arecord failed: {e}"
        return True, f"Microphone ready: {src}"

    async def start_recording(self, path: str = "/tmp/kaz-ai-recording.wav", max_duration: int = 30):
        """Record via ffmpeg/parec fallback."""
        self.recording = True
        cmd = ["ffmpeg", "-y", "-f", "pulse", "-i", "default", "-t", str(max_duration), path]
        if not shutil.which("ffmpeg"):
            raise RuntimeError("ffmpeg not found — install via sudo dnf install ffmpeg")
        proc = await asyncio.create_subprocess_exec(*cmd, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)
        return proc

    async def stop_recording(self, proc):
        if proc and proc.returncode is None:
            proc.terminate()
            try:
                await asyncio.wait_for(proc.wait(), timeout=2)
            except asyncio.TimeoutError:
                proc.kill()
        self.recording = False

    async def record_with_vad(
        self,
        output_path: str = "/tmp/kaz-ai-voice.wav",
        max_duration: float = 10.0,
        vad_segmenter: Optional[VADSegmenter] = None,
        overlay_cb: Optional[callable] = None,
    ) -> Tuple[bool, str]:
        """Streams audio via ffmpeg pipe, runs Silero VAD, and stops as soon as user completes speech turn.

        Ensures full audio preservation while providing fast VAD turn termination.
        """
        segmenter = vad_segmenter or VADSegmenter()
        segmenter.reset()

        # parec starts much faster than ffmpeg, so less of the first word is lost.
        if shutil.which("parec"):
            cmd = ["parec", "--rate=16000", "--channels=1", "--format=s16le", "--latency-msec=30"]
        elif shutil.which("ffmpeg"):
            cmd = ["ffmpeg", "-y", "-loglevel", "quiet", "-f", "pulse", "-i", "default",
                   "-ar", "16000", "-ac", "1", "-f", "s16le", "pipe:1"]
        else:
            raise RuntimeError("Neither parec nor ffmpeg found")

        proc = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.DEVNULL
        )

        from app.audio.levels import MicMeter
        from app.ui.bridge import send_level
        meter = MicMeter()
        self.recording = True
        chunk_size = 1024  # 512 samples at 16kHz 16-bit PCM = 32ms
        loop_start = asyncio.get_event_loop().time()
        has_speech = False
        full_pcm = bytearray()

        try:
            while True:
                now = asyncio.get_event_loop().time()
                if (now - loop_start) >= max_duration:
                    break

                try:
                    # Silero needs exact 512-sample frames; a plain read() can return a partial chunk.
                    frame = await proc.stdout.readexactly(chunk_size)
                except asyncio.IncompleteReadError:
                    break

                full_pcm.extend(frame)
                send_level(meter.level(frame))   # the island's waveform shows what the microphone really hears
                state, prob = segmenter.push_frame(frame)

                if state in ("speech_start", "speech_continue"):
                    has_speech = True
                    if overlay_cb and state == "speech_start":
                        overlay_cb("Listening...", "Speech detected...")

                if state == "speech_end":
                    has_speech = True
                    break

        finally:
            self.recording = False
            try:
                from app.ui.bridge import send_level
                send_level(0.0)
            except Exception:
                pass
            if proc.returncode is None:
                proc.terminate()
                try:
                    await asyncio.wait_for(proc.wait(), timeout=0.5)
                except asyncio.TimeoutError:
                    proc.kill()

        # Prefer extracted VAD speech segment if available, otherwise preserve full recorded PCM
        min_speech_bytes = int(16000 * 0.3 * 2)  # 0.3 sec = 9600 bytes
        if len(segmenter.speech_audio) >= min_speech_bytes:
            audio_to_write = segmenter.speech_audio
        elif len(full_pcm) >= min_speech_bytes:
            audio_to_write = full_pcm
        else:
            return False, "No audio captured (too short)."

        # Write recorded PCM frames to 16kHz mono WAV file
        with wave.open(output_path, "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(16000)
            wf.writeframes(audio_to_write)

        return True, output_path
