"""Fedora / GNOME / Wayland platform adapter (primary supported target)."""
from __future__ import annotations

import shutil
from typing import Tuple

from app.platform.base import PlatformAdapter, PlatformCapabilities, PlatformInfo


class FedoraGnomeWaylandAdapter(PlatformAdapter):
    """Platform adapter backed by GNOME Wayland, XDG Portals, PipeWire, and systemd."""

    name = "fedora-gnome-wayland"

    def __init__(self, info: PlatformInfo):
        super().__init__(info)

    def capabilities(self) -> PlatformCapabilities:
        return PlatformCapabilities(
            clipboard=bool(shutil.which("wl-paste") or shutil.which("xclip")),
            screenshot=bool(shutil.which("gdbus") or shutil.which("gnome-screenshot")),
            hotkey_portal=bool(shutil.which("gdbus")),
            key_hold=True,
            audio_control=bool(shutil.which("pactl") or shutil.which("wpctl")),
            notifications=bool(shutil.which("notify-send")),
            app_launcher=True,
            window_info=bool(shutil.which("gdbus")),
            power_control=bool(shutil.which("systemctl")),
        )

    def get_clipboard(self) -> str:
        from app.desktop.clipboard import get_clipboard
        return get_clipboard()

    def set_clipboard(self, text: str) -> bool:
        from app.desktop.clipboard import set_clipboard
        return set_clipboard(text)

    def get_active_app(self) -> str:
        from app.desktop.windows import get_active_app
        return get_active_app()

    def get_window_title(self) -> str:
        from app.desktop.windows import get_window_title
        return get_window_title()

    def notify(self, title: str, body: str = "", urgency: str = "normal") -> bool:
        from app.desktop.notifications import notify
        return notify(title, body, urgency=urgency)

    async def take_screenshot(self, to_clipboard: bool = True) -> Tuple[bool, str]:
        from app.desktop.screenshot import take_screenshot
        return await take_screenshot(to_clipboard=to_clipboard)

    async def open_application(self, name: str) -> Tuple[bool, str]:
        from app.tools.applications import OpenApplicationArgs, open_application
        return await open_application(OpenApplicationArgs(name=name))

    async def set_volume(self, level: int, change: str = "set") -> Tuple[bool, str]:
        from app.tools.media import SetVolumeArgs, set_volume
        return await set_volume(SetVolumeArgs(level=level, change=change))

    async def media_control(self, action: str) -> Tuple[bool, str]:
        from app.tools.media import MediaControlArgs, media_control
        return await media_control(MediaControlArgs(action=action))

    async def lock_screen(self) -> Tuple[bool, str]:
        from app.tools.daily import EmptyArgs, lock_screen
        return await lock_screen(EmptyArgs())
