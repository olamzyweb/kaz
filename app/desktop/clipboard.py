"""Clipboard via wl-clipboard (Wayland) with fallback."""
from __future__ import annotations
import shutil
import subprocess

def get_clipboard() -> str:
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
