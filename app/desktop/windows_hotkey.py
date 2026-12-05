"""Windows global hotkey via Win32 RegisterHotKey.

Registers a system-wide hotkey (default: Win+Space) and invokes a callback
when pressed. Runs a dedicated message loop in a background thread so it
doesn't block the asyncio event loop.

Mirrors the Linux HotkeyManager pattern: on Windows the hotkey fires
`kaz-ai toggle` through a callback rather than through GNOME settings.
"""

from __future__ import annotations

import ctypes
import ctypes.wintypes
import logging
import threading
from typing import Callable, Optional

logger = logging.getLogger("kaz-ai.hotkey")

# Windows message and modifier constants
WM_HOTKEY = 0x0312
WM_QUIT = 0x0012
HWND_MESSAGE = ctypes.c_void_p(-3)

MOD_WIN = 0x0008
MOD_SHIFT = 0x0004
MOD_CONTROL = 0x0002
MOD_ALT = 0x0001

VK_SPACE = 0x20

# Window procedure type: HWND, UINT, WPARAM, LPARAM -> LRESULT
_WNDPROC = ctypes.WINFUNCTYPE(
    ctypes.c_long,
    ctypes.c_void_p,
    ctypes.c_uint,
    ctypes.c_void_p,
    ctypes.c_void_p,
)


class WindowsHotkeyManager:
    """Global hotkey manager for Windows using Win32 RegisterHotKey."""

    def __init__(self, key: str = "Win+Space", hotkey_id: int = 0xBEEF):
        self.key = key
        self.hotkey_id = hotkey_id
        self._callback: Optional[Callable[[], None]] = None
        self._thread: Optional[threading.Thread] = None
        self._stop_event = threading.Event()
        self._hwnd: Optional[ctypes.c_void_p] = None
        self._hinst = ctypes.windll.kernel32.GetModuleHandleW(None)

    # ------------------------------------------------------------------
    # Public API (mirrors app.desktop.hotkey.HotkeyManager)
    # ------------------------------------------------------------------

    def on_trigger(self, callback: Callable[[], None]) -> None:
        """Register the callback invoked when the hotkey is pressed."""
        self._callback = callback

    def start(self) -> bool:
        """Start the hotkey message loop in a background daemon thread."""
        if self._thread is not None and self._thread.is_alive():
            logger.warning("Hotkey listener already running")
            return True
        self._stop_event.clear()
        self._thread = threading.Thread(target=self._message_loop, daemon=True, name="kaz-hotkey")
        self._thread.start()
        return True

    def stop(self) -> None:
        """Stop the hotkey listener and clean up the window."""
        self._stop_event.set()
        if self._hwnd is not None:
            ctypes.windll.user32.PostMessageW(self._hwnd, WM_QUIT, 0, 0)
        if self._thread is not None and self._thread.is_alive():
            self._thread.join(timeout=5.0)
        self._thread = None

    # ------------------------------------------------------------------
    # Internals
    # ------------------------------------------------------------------

    def _parse_key(self, key: str) -> tuple[int, int]:
        """Parse a string like 'Win+Space' into (modifiers, virtual_key)."""
        mods = 0
        vk = 0
        for part in key.lower().split("+"):
            part = part.strip()
            if part in ("win", "windows", "lwin", "rwin"):
                mods |= MOD_WIN
            elif part == "shift":
                mods |= MOD_SHIFT
            elif part in ("ctrl", "control"):
                mods |= MOD_CONTROL
            elif part == "alt":
                mods |= MOD_ALT
            elif part == "space":
                vk = VK_SPACE
        return mods, vk

    @_WNDPROC
    def _wnd_proc(self, hwnd: ctypes.c_void_p, msg: ctypes.c_uint,
                  wparam: ctypes.c_void_p, lparam: ctypes.c_void_p) -> ctypes.c_long:
        if msg == WM_HOTKEY and ctypes.c_void_p(wparam).value == self.hotkey_id:
            if self._callback is not None:
                try:
                    self._callback()
                except Exception:
                    logger.exception("Hotkey callback raised")
        return ctypes.windll.user32.DefWindowProcW(hwnd, msg, wparam, lparam)

    def _message_loop(self) -> None:
        mods, vk = self._parse_key(self.key)

        # Register a window class for our message-only window
        class_name = "KAZHotkeyWindow"
        wc = ctypes.wintypes.WNDCLASSEXW()
        wc.cbSize = ctypes.sizeof(ctypes.wintypes.WNDCLASSEXW)
        wc.lpfnWndProc = self._wnd_proc
        wc.hInstance = self._hinst
        wc.lpszClassName = class_name

        if not ctypes.windll.user32.RegisterClassExW(ctypes.byref(wc)):
            logger.error("Failed to register hotkey window class")
            return

        # Create a message-only window (no UI, no taskbar entry)
        self._hwnd = ctypes.windll.user32.CreateWindowExW(
            0,
            class_name,
            "KAZ Hotkey",
            0,  # style
            0, 0, 0, 0,  # x, y, width, height
            HWND_MESSAGE,  # parent: message-only window
            None,  # menu
            self._hinst,
            None,  # lpParam
        )

        if self._hwnd is None:
            logger.error("Failed to create hotkey message window")
            return

        # Register the global hotkey
        if not ctypes.windll.user32.RegisterHotKey(self._hwnd, self.hotkey_id, mods, vk):
            logger.error(
                "Failed to register hotkey %s (mods=0x%x, vk=0x%x)", self.key, mods, vk
            )
            return

        logger.info("Hotkey %s registered via Win32 RegisterHotKey", self.key)

        # Message loop — blocks until PostQuitMessage is received
        msg = ctypes.wintypes.MSG()
        while not self._stop_event.is_set():
            result = ctypes.windll.user32.GetMessageW(ctypes.byref(msg), None, 0, 0)
            if result == 0:  # WM_QUIT
                break
            if result == -1:  # error
                continue
            ctypes.windll.user32.TranslateMessage(ctypes.byref(msg))
            ctypes.windll.user32.DispatchMessageW(ctypes.byref(msg))

        # Cleanup
        if self._hwnd is not None:
            ctypes.windll.user32.UnregisterHotKey(self._hwnd, self.hotkey_id)
            ctypes.windll.user32.DestroyWindow(self._hwnd)
            self._hwnd = None

        logger.info("Hotkey listener stopped")