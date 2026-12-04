"""Windows platform adapter for KAZ AI."""

from __future__ import annotations

import ctypes
import shutil
from typing import Tuple

from app.platform.base import PlatformAdapter, PlatformCapabilities, PlatformInfo


def _has_module(module_name: str) -> bool:
    try:
        __import__(module_name)
        return True
    except ImportError:
        return False


class WindowsAdapter(PlatformAdapter):
    """Platform adapter backed by Win32 APIs and Windows Core Audio."""

    name = "windows"

    def __init__(self, info: PlatformInfo):
        super().__init__(info)

    def capabilities(self) -> PlatformCapabilities:
        return PlatformCapabilities(
            clipboard=_has_module("win32clipboard"),
            screenshot=_has_module("mss"),
            hotkey_portal=_has_module("pywin32"),
            key_hold=_has_module("pywin32"),
            audio_control=_has_module("pycaw"),
            notifications=_has_module("win10toast") or _has_module("pywin32"),
            app_launcher=True,
            window_info=_has_module("pywin32"),
            power_control=True,
        )

    def get_clipboard(self) -> str:
        if not _has_module("win32clipboard"):
            return ""
        import win32clipboard
        import win32con
        try:
            win32clipboard.OpenClipboard()
            data = win32clipboard.GetClipboardData(win32con.CF_UNICODETEXT)
            win32clipboard.CloseClipboard()
            return str(data)
        except Exception:
            try:
                win32clipboard.CloseClipboard()
            except Exception:
                pass
            return ""

    def set_clipboard(self, text: str) -> bool:
        if not _has_module("win32clipboard"):
            return False
        import win32clipboard
        import win32con
        try:
            win32clipboard.OpenClipboard()
            win32clipboard.EmptyClipboard()
            win32clipboard.SetClipboardData(win32con.CF_UNICODETEXT, text)
            win32clipboard.CloseClipboard()
            return True
        except Exception:
            try:
                win32clipboard.CloseClipboard()
            except Exception:
                pass
            return False

    def get_active_app(self) -> str:
        if not _has_module("win32gui"):
            return "unknown"
        import win32gui
        import win32process
        try:
            hwnd = win32gui.GetForegroundWindow()
            _, pid = win32process.GetWindowThreadProcessId(hwnd)
            import win32api
            handle = win32api.OpenProcess(
                0x00001000 | 0x00000010,
                False,
                pid,
            )
            name = win32process.GetModuleFileNameEx(handle, 0)
            win32api.CloseHandle(handle)
            return name.split("\\")[-1] if name else "unknown"
        except Exception:
            return "unknown"

    def get_window_title(self) -> str:
        if not _has_module("win32gui"):
            return "unknown"
        import win32gui
        try:
            hwnd = win32gui.GetForegroundWindow()
            return win32gui.GetWindowText(hwnd) or "unknown"
        except Exception:
            return "unknown"

    def notify(self, title: str, body: str = "", urgency: str = "normal") -> bool:
        if _has_module("win10toast"):
            from win10toast import ToastNotifier
            try:
                toaster = ToastNotifier()
                toaster.show_toast(title, body, duration=5, threaded=True)
                return True
            except Exception:
                pass
        if _has_module("pywin32"):
            import win32gui
            import win32con
            try:
                win32gui.MessageBox(0, body, title, win32con.MB_OK | win32con.MB_ICONINFORMATION)
                return True
            except Exception:
                pass
        return False

    async def take_screenshot(self, to_clipboard: bool = True) -> Tuple[bool, str]:
        if not _has_module("mss"):
            return False, "Screenshots are not yet implemented for windows. Install mss."
        from mss import mss
        from mss.tools import to_png
        import tempfile
        import os
        try:
            with mss() as sct:
                monitor = sct.monitors[0]
                screenshot = sct.grab(monitor)
                fd, path = tempfile.mkstemp(suffix=".png", prefix="kaz-screenshot-")
                os.close(fd)
                to_png(screenshot.raw, screenshot.size, output=path)
                return True, path
        except Exception as exc:
            return False, f"Screenshot failed: {exc}"

    async def open_application(self, name: str) -> Tuple[bool, str]:
        import os
        try:
            os.startfile(name)
            return True, f"Opened {name}."
        except Exception as exc:
            return False, f"Failed to open {name}: {exc}"

    async def set_volume(self, level: int, change: str = "set") -> Tuple[bool, str]:
        if not _has_module("pycaw"):
            return False, "Volume control is not yet implemented for windows. Install pycaw."
        from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume
        from comtypes import CLSCTX_ALL
        from ctypes import cast, POINTER
        try:
            devices = AudioUtilities.GetSpeakers()
            interface = devices.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None)
            volume = cast(interface, POINTER(IAudioEndpointVolume))
            if change == "set":
                volume.SetMasterVolumeLevelScalar(level / 100.0, None)
            elif change == "up":
                current = volume.GetMasterVolumeLevelScalar()
                volume.SetMasterVolumeLevelScalar(min(1.0, current + level / 100.0), None)
            elif change == "down":
                current = volume.GetMasterVolumeLevelScalar()
                volume.SetMasterVolumeLevelScalar(max(0.0, current - level / 100.0), None)
            return True, f"Volume {change} to {level}."
        except Exception as exc:
            return False, f"Volume control failed: {exc}"

    async def media_control(self, action: str) -> Tuple[bool, str]:
        if not _has_module("pywin32"):
            return False, "Media control is not yet implemented for windows. Install pywin32."
        import win32api
        import win32con
        vk_map = {
            "play_pause": 0xB3,
            "play": 0xB3,
            "pause": 0xB3,
            "next": 0xB0,
            "previous": 0xB1,
            "stop": 0xB2,
        }
        vk = vk_map.get(action.lower())
        if vk is None:
            return False, f"Unknown media action: {action}"
        try:
            win32api.keybd_event(vk, 0, 0, 0)
            win32api.keybd_event(vk, 0, win32con.KEYEVENTF_KEYUP, 0)
            return True, f"Media {action} sent."
        except Exception as exc:
            return False, f"Media control failed: {exc}"

    async def lock_screen(self) -> Tuple[bool, str]:
        try:
            ctypes.windll.user32.LockWorkStation()
            return True, "Workstation locked."
        except Exception as exc:
            return False, f"Lock screen failed: {exc}"