"""Audio.

Cross-platform audio pipeline for KAZ AI.
Default target: Fedora Linux / GNOME / Wayland.
Windows port available via optional dependencies and platform-aware init.
"""

from __future__ import annotations

import os
from pathlib import Path
import sys
from typing import Literal

from app.core.config import get_config

# Platform-aware configuration
_config = get_config()
_platform = sys.platform

# Default Windows config paths
_WINDOWS_APP_DATA = Path(os.environ.get("APPDATA", Path.home() / "AppData" / "Roaming")) / "KAZ AI"
_WINDOWS_LOCAL_DATA = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local")) / "KAZ AI"

# Cross-platform fallback paths
_FALLBACK_APP_DATA = Path.home() / ".config" / "kaz-ai"
_FALLBACK_LOCAL_DATA = Path.home() / ".local" / "share" / "kaz-ai"
