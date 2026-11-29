"""Window / active app awareness via D-Bus / GNOME."""
from __future__ import annotations
import subprocess

def get_active_app() -> str:
    try:
        # Use gdbus to query GNOME Shell if available
        out = subprocess.check_output(
            ["gdbus", "call", "--session", "--dest", "org.gnome.Shell",
             "--object-path", "/org/gnome/Shell",
             "--method", "org.gnome.Shell.Eval", "global.display.focus_window ? global.display.focus_window.get_wm_class() : 'unknown'"],
            text=True, timeout=3
        )
        return out.strip()
    except Exception:
        return "unknown"

def get_window_title() -> str:
    try:
        out = subprocess.check_output(
            ["gdbus", "call", "--session", "--dest", "org.gnome.Shell",
             "--object-path", "/org/gnome/Shell",
             "--method", "org.gnome.Shell.Eval", "global.display.focus_window ? global.display.focus_window.get_title() : 'unknown'"],
            text=True, timeout=3
        )
        return out.strip()
    except Exception:
        return "unknown"
