"""Overlay controls for the Interview Copilot.

Wraps the existing KAZ overlay (app.ui.overlay), which bridges to the
Electron HUD. Tracks the copilot window state: visible, compact view, and
always on top. The HUD events are best-effort: when the HUD is not running
the calls return False and nothing breaks.
"""
from __future__ import annotations
from typing import Optional


class CopilotOverlay:
    def __init__(self, overlay=None):
        if overlay is None:
            from app.ui.overlay import get_overlay
            overlay = get_overlay()
        self._overlay = overlay
        self.visible = False
        self.compact = False
        self.always_on_top = True

    def _send(self, event: dict) -> bool:
        try:
            from app.ui.bridge import send
            return send(event)
        except Exception:
            return False

    def show_answer(self, text: str) -> None:
        self.visible = True
        self._overlay.show("Listening", text[:120])
        self._send({"type": "copilot", "action": "answer", "text": text})

    def show_state(self, state: str, text: str = "") -> None:
        self.visible = True
        self._overlay.show(state, text)

    def hide(self) -> None:
        self.visible = False
        self._overlay.hide()
        self._send({"type": "copilot", "action": "hide"})

    def set_compact(self, compact: bool) -> bool:
        """Compact view: a small window that can be moved anywhere."""
        self.compact = bool(compact)
        return self._send({"type": "copilot", "action": "compact", "compact": self.compact})

    def set_always_on_top(self, always_on_top: bool) -> bool:
        """Keep the copilot window visible above other windows."""
        self.always_on_top = bool(always_on_top)
        return self._send({"type": "copilot", "action": "always_on_top", "always_on_top": self.always_on_top})

    def set_visibility(self, show: bool) -> bool:
        try:
            from app.ui.bridge import send_visibility
            return send_visibility(show)
        except Exception:
            return False
