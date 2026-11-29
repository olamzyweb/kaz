"""HUD Overlay & Desktop Notifications for KAZ AI."""
from __future__ import annotations
import contextvars
import re
import shutil
import subprocess

STATE_ICONS = {
    "Idle": "⚙️  KAZ ACTIVE",
    "Listening": "🎙️  LISTENING...",
    "Transcribing": "⚡ TRANSCRIBING VOICE",
    "Thinking": "🧠 KAZ REASONING",
    "Executing": "🚀 EXECUTING PROTOCOL",
    "Speaking": "🗣️  KAZ VOICE",
    "Dictating": "✍️  DICTATING TEXT",
    "Error": "⚠️ SYSTEM ALERT",
}

ARC_ANIMATIONS = [
    "   ⚡ [ ✹ ✦ KAZ AI ONLINE ✦ ✹ ] ⚡   ",
    "  🌀 [ ── ◈ ── KAZ REACTOR ── ◈ ── ] 🌀  ",
    "   ✦ [ ✦ ⚡ PROTOCOL ACTIVE ⚡ ✦ ] ✦   ",
]

# Set while answering a typed message / highlighted-text question: the answer is written in the HUD card,
# so the island must not claim "Speaking" (nothing is spoken) and just returns to its idle capsule.
silent_reply = contextvars.ContextVar("kaz_silent_reply", default=False)

class Overlay:
    def __init__(self):
        self.visible = False
        self.state = "Idle"
        self._step = 0

    def show(self, state: str = "Listening", text: str = "KAZ AI at your service"):
        if state == "Speaking" and silent_reply.get():
            state, text = "Idle", ""
        self.state = state
        self.visible = True

        # Electron HUD (ui/) handles the visuals when it's running.
        from app.ui.bridge import send_state
        if send_state(state, text):
            return

        # HUD not running: log only (no desktop toast, no terminal banner).
        import logging
        logging.getLogger("kaz-ai.overlay").info("[%s] %s", state, text)

    def hide(self):
        self.visible = False
        from app.ui.bridge import send_state
        send_state("idle")

    def update(self, state: str, text: str = ""):
        self.show(state, text)

_overlay: Overlay | None = None

def get_overlay() -> Overlay:
    global _overlay
    if _overlay is None:
        _overlay = Overlay()
    return _overlay
