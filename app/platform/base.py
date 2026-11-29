"""Platform abstraction base classes and host detection for KAZ AI.

Any contributor porting KAZ AI to a new OS, Linux distro, display server,
desktop environment, or device should subclass `PlatformAdapter` and register
it in `app/platform/__init__.py`.
"""
from __future__ import annotations

import os
import platform
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Dict, Tuple


@dataclass(frozen=True)
class PlatformInfo:
    """Normalized description of the current host OS, display, and hardware."""

    os_name: str           # "linux", "darwin", "windows"
    distro: str            # e.g. "fedora", "ubuntu", "arch", or ""
    display_server: str    # "wayland", "x11", "quartz", "win32", "headless"
    desktop_env: str       # e.g. "gnome", "kde", "sway", "hyprland", ""
    arch: str              # e.g. "x86_64", "arm64", "aarch64"

    def to_dict(self) -> Dict[str, str]:
        return asdict(self)


@dataclass(frozen=True)
class PlatformCapabilities:
    """Capabilities supported by the active PlatformAdapter."""

    clipboard: bool = False
    screenshot: bool = False
    hotkey_portal: bool = False
    key_hold: bool = False
    audio_control: bool = False
    notifications: bool = False
    app_launcher: bool = False
    window_info: bool = False
    power_control: bool = False

    def to_dict(self) -> Dict[str, bool]:
        return asdict(self)


def _read_os_release_id() -> str:
    path = Path("/etc/os-release")
    if not path.exists():
        return ""
    try:
        for line in path.read_text(encoding="utf-8", errors="ignore").splitlines():
            if line.startswith("ID="):
                return line.split("=", 1)[1].strip().strip('"').lower()
    except OSError:
        pass
    return ""


def detect_platform() -> PlatformInfo:
    """Detect OS, distro, display server, desktop environment, and CPU architecture."""
    raw_sys = sys.platform.lower()
    if raw_sys.startswith("linux"):
        os_name = "linux"
        distro = _read_os_release_id()
        session = os.environ.get("XDG_SESSION_TYPE", "").strip().lower()
        if session in ("wayland", "x11"):
            display_server = session
        elif os.environ.get("WAYLAND_DISPLAY"):
            display_server = "wayland"
        elif os.environ.get("DISPLAY"):
            display_server = "x11"
        else:
            display_server = "headless"
        desktop_env = os.environ.get("XDG_CURRENT_DESKTOP", "").split(":")[0].strip().lower()
    elif raw_sys == "darwin":
        os_name = "darwin"
        distro = "macos"
        display_server = "quartz"
        desktop_env = "aqua"
    elif raw_sys in ("win32", "cygwin"):
        os_name = "windows"
        distro = "windows"
        display_server = "win32"
        desktop_env = "explorer"
    else:
        os_name = raw_sys
        distro = ""
        display_server = "headless"
        desktop_env = ""

    return PlatformInfo(
        os_name=os_name,
        distro=distro,
        display_server=display_server,
        desktop_env=desktop_env,
        arch=platform.machine().lower() or "unknown",
    )


class PlatformAdapter:
    """Interface for OS- and device-specific desktop integrations.

    Subclasses implement the subset of capabilities available on their target
    platform. Default methods return safe, non-crashing fallbacks so new ports
    can be built incrementally.
    """

    name: str = "generic"

    def __init__(self, info: PlatformInfo):
        self.info = info

    def capabilities(self) -> PlatformCapabilities:
        return PlatformCapabilities()

    def get_clipboard(self) -> str:
        return ""

    def set_clipboard(self, text: str) -> bool:
        return False

    def get_active_app(self) -> str:
        return "unknown"

    def get_window_title(self) -> str:
        return "unknown"

    def notify(self, title: str, body: str = "", urgency: str = "normal") -> bool:
        return False

    async def take_screenshot(self, to_clipboard: bool = True) -> Tuple[bool, str]:
        return False, f"Screenshots are not yet implemented for {self.name}."

    async def open_application(self, name: str) -> Tuple[bool, str]:
        return False, f"App launching is not yet implemented for {self.name}."

    async def set_volume(self, level: int, change: str = "set") -> Tuple[bool, str]:
        return False, f"Volume control is not yet implemented for {self.name}."

    async def media_control(self, action: str) -> Tuple[bool, str]:
        return False, f"Media control is not yet implemented for {self.name}."

    async def lock_screen(self) -> Tuple[bool, str]:
        return False, f"Lock screen is not yet implemented for {self.name}."

    def status_summary(self) -> Dict[str, Any]:
        return {
            "adapter": self.name,
            "platform": self.info.to_dict(),
            "capabilities": self.capabilities().to_dict(),
        }
