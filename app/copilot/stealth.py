"""Stealth fallback for the Interview Copilot.

Plain truth first: GNOME on Wayland has no API to hide a window from screen
capture or screen sharing. No code in this file can guarantee invisibility.
What this module does instead, best-effort:

1. Manual hide hotkey: one keypress hides the overlay window at once.
2. PipeWire watcher: while a screen capture session is active (a video
   stream node appears in the PipeWire graph), the overlay hides itself, and
   shows again when the session ends. That keeps the window out of recordings
   and shares, at the cost of the answers being hidden while sharing.

Both are fallbacks. The docs must say so, and per-case test results decide
what is claimed, not this file.
"""
from __future__ import annotations
import json
import shutil
import subprocess
import threading
import time
from typing import Callable, Optional


def _pw_dump() -> list[dict]:
    """Current PipeWire graph nodes, or an empty list when unavailable."""
    if not shutil.which("pw-dump"):
        return []
    try:
        out = subprocess.check_output(["pw-dump"], text=True, timeout=10)
        return json.loads(out)
    except Exception:
        return []


def capture_active(nodes: Optional[list[dict]] = None) -> bool:
    """True when a screen capture session is live in the PipeWire graph.

    A screencast shows up as a video stream node, typically owned by the
    desktop portal. Any video stream node counts, because a recording or a
    share is a video stream either way.
    """
    nodes = _pw_dump() if nodes is None else nodes
    for node in nodes:
        props = (node.get("info") or {}).get("props") or {}
        if props.get("media.class") == "Stream/Input/Video":
            return True
    return False


class StealthWatcher:
    """Poll the PipeWire graph and hide the overlay while capture is active."""

    def __init__(self, on_hide: Callable[[], None], on_show: Callable[[], None],
                 poll_seconds: float = 2.0):
        self.on_hide = on_hide
        self.on_show = on_show
        self.poll_seconds = max(0.5, float(poll_seconds))
        self._thread: Optional[threading.Thread] = None
        self._stop = threading.Event()
        self.active = False

    @staticmethod
    def available() -> bool:
        return shutil.which("pw-dump") is not None

    def status(self) -> str:
        if not self.available():
            return "PipeWire watcher unavailable: pw-dump not found"
        return "watching for capture sessions" if self.active else "watcher idle"

    def start(self) -> bool:
        if not self.available() or self._thread is not None:
            return False
        self._stop.clear()
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()
        return True

    def stop(self) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=5)
        self._thread = None

    def _loop(self) -> None:
        self.active = True
        hidden = False
        try:
            while not self._stop.wait(self.poll_seconds):
                active = capture_active()
                if active and not hidden:
                    hidden = True
                    self.on_hide()
                elif not active and hidden:
                    hidden = False
                    self.on_show()
        finally:
            self.active = False
            if hidden:
                self.on_show()


class HideHotkey:
    """Manual hide hotkey: one keypress hides the overlay window at once."""

    def __init__(self, key: str = "Super+H", on_hide: Optional[Callable[[], None]] = None):
        self.key = key
        self.on_hide = on_hide
        self._manager = None

    async def register(self) -> tuple[bool, str]:
        from app.desktop.hotkey import HotkeyManager
        self._manager = HotkeyManager(key=self.key, portal_id="kaz-ai-copilot-hide")
        if self.on_hide is not None:
            self._manager.on_trigger(self.on_hide)
        return await self._manager.register()

    async def unregister(self) -> None:
        if self._manager is not None:
            await self._manager.unregister()
