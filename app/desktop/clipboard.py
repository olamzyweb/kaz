"""Clipboard via wl-clipboard (Wayland) with fallback; the Win32 clipboard on Windows."""
from __future__ import annotations
import asyncio
import shutil
import subprocess
import sys

IS_WINDOWS = sys.platform == "win32"
_VK_CONTROL, _VK_C, _KEYUP = 0x11, 0x43, 0x0002

def _windows():
    from app.platform import get_platform_adapter
    return get_platform_adapter()

async def copy_selection_windows() -> str:
    """Press Ctrl+C in the focused app and return what it copied, then put the previous clipboard text back.
    The clipboard sequence number shows whether the app copied anything, so selecting the same text twice
    still works and an empty selection never returns stale clipboard content."""
    import ctypes
    user32 = ctypes.windll.user32
    before = get_clipboard()
    seq = user32.GetClipboardSequenceNumber()
    for vk, flags in ((_VK_CONTROL, 0), (_VK_C, 0), (_VK_C, _KEYUP), (_VK_CONTROL, _KEYUP)):
        user32.keybd_event(vk, 0, flags, 0)
    for _ in range(25):  # up to ~0.5s for the app to copy
        await asyncio.sleep(0.02)
        if user32.GetClipboardSequenceNumber() != seq:
            break
    else:
        return ""
    await asyncio.sleep(0.03)  # let the app finish writing every format
    copied = get_clipboard()
    if before:
        set_clipboard(before)
    return copied

def get_clipboard() -> str:
    if IS_WINDOWS:
        return _windows().get_clipboard()
    if shutil.which("wl-paste"):
        try:
            return subprocess.check_output(["wl-paste", "-n"], text=True, timeout=3)
        except Exception:
            pass
    if shutil.which("xclip"):
        try:
            return subprocess.check_output(["xclip", "-selection", "clipboard", "-o"], text=True, timeout=3)
        except Exception:
            pass
    return ""

def set_clipboard(text: str) -> bool:
    if IS_WINDOWS:
        return _windows().set_clipboard(text)
    if shutil.which("wl-copy"):
        try:
            subprocess.run(["wl-copy"], input=text.encode(), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=3)
            return True
        except Exception:
            pass
    if shutil.which("xclip"):
        try:
            subprocess.run(["xclip", "-selection", "clipboard"], input=text.encode(), timeout=3)
            return True
        except Exception:
            pass
    return False

async def get_selected_text() -> str:
    if IS_WINDOWS:
        text = await copy_selection_windows()
        return text or "[No selected text. Highlight some text and try again.]"
    # Wayland: selection is clipboard; fallback instruct user to copy
    if shutil.which("wl-paste"):
        try:
            # wl-paste --primary for selection
            return subprocess.check_output(["wl-paste", "-p", "-n"], text=True, timeout=3)
        except Exception:
            pass
    text = get_clipboard()
    if text:
        return text
    return "[No selected text — copy the text and try again.]"
