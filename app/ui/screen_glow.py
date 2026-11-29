"""Gemini-style Desktop Screen-Edge Animated LED Glow Overlay.

Renders transparent full-screen border lights (Cyan, Magenta, Purple, Electric Blue)
with a dynamic bouncy wave effect when KAZ is listening, thinking, or speaking.
"""
from __future__ import annotations

import math
import sys
import threading
import time
from typing import Optional

try:
    import gi
    gi.require_version('Gtk', '3.0')
    gi.require_version('Gdk', '3.0')
    from gi.repository import Gtk, Gdk, GLib
    import cairo
    HAS_GTK = True
except Exception:
    HAS_GTK = False


class GeminiGlowWindow:
    def __init__(self):
        if not HAS_GTK:
            return

        self.window = Gtk.Window(type=Gtk.WindowType.POPUP)
        self.window.set_app_paintable(True)
        self.window.set_decorated(False)
        self.window.set_keep_above(True)

        screen = self.window.get_screen()
        visual = screen.get_rgba_visual()
        if visual and screen.is_composited():
            self.window.set_visual(visual)

        # Full screen geometry
        display = Gdk.Display.get_default()
        monitor = display.get_primary_monitor() if display else None
        if monitor:
            geom = monitor.get_geometry()
            self.w, self.h = geom.width, geom.height
        else:
            self.w, self.h = 1920, 1080

        self.window.set_default_size(self.w, self.h)
        self.window.move(0, 0)

        # Make input region empty so clicks pass through completely to underlying windows
        region = cairo.Region()
        self.window.input_shape_combine_region(region)

        self.state = "Listening"
        self.t = 0.0
        self.opacity = 1.0
        self.window.connect("draw", self.on_draw)

        # 60 FPS animation timer
        GLib.timeout_add(16, self.on_animate)

    def on_animate(self):
        self.t += 0.03
        self.window.queue_draw()
        return True

    def on_draw(self, widget, cr):
        w = self.window.get_allocated_width() or self.w
        h = self.window.get_allocated_height() or self.h

        # Clear background to 100% transparent
        cr.set_source_rgba(0, 0, 0, 0)
        cr.set_operator(cairo.OPERATOR_SOURCE)
        cr.paint()
        cr.set_operator(cairo.OPERATOR_OVER)

        if self.state == "Idle":
            return False

        # Calculate bouncy effect height based on state
        if self.state == "Speaking":
            # Gemini multi-color bouncy bounce wave effect
            bounce = math.abs(math.sin(self.t * 5.0)) * 22 + 16
        elif self.state in ("Thinking", "Transcribing", "Reasoning"):
            # Steady pulsing glow
            bounce = 18 + math.sin(self.t * 3.0) * 8
        else:
            # Listening state: subtle cyan electric aura
            bounce = 14 + math.sin(self.t * 2.0) * 5

        border_size = int(bounce)

        # Create multi-stop glowing color gradient
        pat = cairo.LinearGradient(0, 0, w, h)
        phase = self.t * 2.0
        
        # Color palette stops: Cyan -> Purple -> Magenta -> Gold -> Electric Blue
        c1 = (math.sin(phase) + 1) / 2.0
        c2 = (math.sin(phase + 2.0) + 1) / 2.0
        c3 = (math.sin(phase + 4.0) + 1) / 2.0

        if self.state == "Speaking":
            # Gemini vibrant rainbow LED bounce
            pat.add_color_stop_rgba(0.0, 0.0, 0.9, 1.0, 0.85 * self.opacity)       # Electric Cyan
            pat.add_color_stop_rgba(0.25, 0.6, 0.1, 0.9, 0.85 * self.opacity)      # Royal Purple
            pat.add_color_stop_rgba(0.50, 0.95, 0.1, 0.55, 0.85 * self.opacity)     # Neon Pink/Magenta
            pat.add_color_stop_rgba(0.75, 1.0, 0.84, 0.0, 0.85 * self.opacity)      # Golden Yellow
            pat.add_color_stop_rgba(1.0, 0.25, 0.5, 1.0, 0.85 * self.opacity)      # Azure Blue
        elif self.state in ("Thinking", "Transcribing", "Reasoning"):
            # Sci-fi magenta purple beam
            pat.add_color_stop_rgba(0.0, 0.5, 0.0, 1.0, 0.8 * self.opacity)
            pat.add_color_stop_rgba(0.5, 0.8, 0.1, 0.8, 0.8 * self.opacity)
            pat.add_color_stop_rgba(1.0, 0.2, 0.8, 1.0, 0.8 * self.opacity)
        else:
            # Listening: Cyan blue glowing pulse
            pat.add_color_stop_rgba(0.0, 0.0, 0.85, 1.0, 0.75 * self.opacity)
            pat.add_color_stop_rgba(0.5, 0.0, 0.95, 0.9, 0.80 * self.opacity)
            pat.add_color_stop_rgba(1.0, 0.1, 0.60, 1.0, 0.75 * self.opacity)

        cr.set_source(pat)

        # Draw glowing borders around all 4 edges of the display screen
        # Top border
        cr.rectangle(0, 0, w, border_size)
        cr.fill()
        # Bottom border
        cr.rectangle(0, h - border_size, w, border_size)
        cr.fill()
        # Left border
        cr.rectangle(0, 0, border_size, h)
        cr.fill()
        # Right border
        cr.rectangle(w - border_size, 0, border_size, h)
        cr.fill()

        return False


class ScreenGlowManager:
    """Manages Gemini desktop screen border LED lights."""
    def __init__(self):
        self._glow_win: Optional[GeminiGlowWindow] = None
        self._thread: Optional[threading.Thread] = None
        self._ready = False

    def start(self):
        if not HAS_GTK or self._ready:
            return
        self._thread = threading.Thread(target=self._run_gtk, daemon=True)
        self._thread.start()

    def _run_gtk(self):
        try:
            self._glow_win = GeminiGlowWindow()
            self._glow_win.window.show_all()
            self._ready = True
            Gtk.main()
        except Exception as e:
            print(f"[ScreenGlow] GTK error: {e}")

    def show_glow(self, state: str = "Listening"):
        if not HAS_GTK:
            return
        if not self._ready:
            self.start()
            time.sleep(0.1)

        if self._glow_win:
            GLib.idle_add(self._apply_state, state)

    def _apply_state(self, state: str):
        if self._glow_win:
            self._glow_win.state = state
            self._glow_win.opacity = 1.0
            self._glow_win.window.show_all()

    def hide_glow(self):
        if self._glow_win:
            GLib.idle_add(self._apply_hide)

    def _apply_hide(self):
        if self._glow_win:
            self._glow_win.state = "Idle"
            self._glow_win.window.hide()


_glow_mgr: Optional[ScreenGlowManager] = None

def get_screen_glow() -> ScreenGlowManager:
    global _glow_mgr
    if _glow_mgr is None:
        _glow_mgr = ScreenGlowManager()
        _glow_mgr.start()
    return _glow_mgr
