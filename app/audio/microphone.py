"""Microphone handling — cross-platform audio capture with sounddevice / PortAudio.

Default: Fedora Linux / PipeWire / PulseAudio (subprocess fallback).
Windows: sounddevice + PortAudio (cross-platform, wheels available).
macOS: sounddevice + CoreAudio.

Both backends share the same API: list_sources(), start_recording(),
stop_recording(), record_with_vad().
"""

from __future__ import annotations

import asyncio
import os
import subprocess
from dataclasses import dataclass
from typing import Optional, Tuple

from app.audio.vad import VADSegmenter, SileroVAD
from app.core.config import get_config
