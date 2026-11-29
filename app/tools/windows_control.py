"""Focused-window control: close / minimize / maximize / restore, via GNOME's own keybindings.

GNOME on Wayland deliberately blocks programmatic window listing and enumeration-based control (no `wmctrl`-style
API, and `org.gnome.Shell.Eval` is disabled by default and can only be re-enabled from GNOME's own Looking Glass
debugger UI, not remotely) — see the note on this in the module docstring of app/desktop/windows.py once added.
What *is* reliably controllable is whatever window currently has focus, through GNOME's own global keybindings,
sent the same way KAZ already sends Shift+Print for screenshots and Ctrl+C for the selection grabber.

One real limit, honestly: GNOME has no global keybinding to un-minimize a specific window (only clicking it in the
Activities overview, or an Alt+Tab cycle, brings it back) — so "minimize" has no keyboard way back from KAZ.
"""
from __future__ import annotations
import asyncio
from pydantic import BaseModel, Field
from app.desktop.screenshot import _ydotool

# Read from `gsettings get org.gnome.desktop.wm.keybindings <action>` on this machine; GNOME lets the user remap
# these, so if KAZ ever misses, check that output before assuming the keys below are wrong.
_KEYS = {
    "close": ("56:1", "62:1", "62:0", "56:0"),        # Alt+F4
    "minimize": ("125:1", "35:1", "35:0", "125:0"),   # Super+H
    "maximize": ("125:1", "103:1", "103:0", "125:0"), # Super+Up
    "unmaximize": ("125:1", "108:1", "108:0", "125:0"),  # Super+Down — undoes maximize, NOT minimize
}

class WindowControlArgs(BaseModel):
    action: str = Field(description="close, minimize, maximize, or unmaximize — applies to the currently focused window")

_LABELS = {"close": "Closed", "minimize": "Minimized", "maximize": "Maximized", "unmaximize": "Un-maximized"}

async def window_control(args: WindowControlArgs):
    action = args.action.strip().lower()
    if action in ("restore", "unminimize", "unmax"):
        action = "unmaximize"
    keys = _KEYS.get(action)
    if not keys:
        return False, f"I don't know how to '{args.action}' a window. I can close, minimize, maximize, or unmaximize."
    ok, err = await asyncio.to_thread(_ydotool, *keys)
    if not ok:
        return False, f"I couldn't do that: {err}"
    extra = " There's no keyboard way for me to bring a minimized window back; click it in the overview." if action == "minimize" else ""
    return True, f"{_LABELS[action]} the active window.{extra}"
