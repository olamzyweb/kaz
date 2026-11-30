"""Drag-to-select a screen area for the Interview Copilot.

A fullscreen overlay window shows while the user drags a rectangle; on
release the selected coordinates go to screen.capture_area, which crops the
portal screenshot. The overlay only picks the rectangle: there is no second
capture path. Tkinter is stdlib, so no new dependency. Without a display or
without tkinter, select_area returns None and the caller carries on without
screen context.
"""
from __future__ import annotations

from typing import Callable, Optional

Rect = tuple[int, int, int, int]

MIN_SELECTION = 4  # px per side; a plain click is not a selection


class AreaSelectUnavailable(Exception):
    """No overlay can be shown (no tkinter, no display, window failed)."""


def normalize_rect(x0: int, y0: int, x1: int, y1: int) -> Rect:
    """Two drag corners in any order become (x, y, width, height)."""
    x, y = min(x0, x1), min(y0, y1)
    return (x, y, abs(x1 - x0), abs(y1 - y0))


def clamp_rect(rect: Rect, width: int, height: int) -> Optional[Rect]:
    """Clip a rect to the screen. None when it has no area on screen."""
    x, y, w, h = rect
    x = max(0, min(x, width))
    y = max(0, min(y, height))
    w = max(0, min(w, width - x))
    h = max(0, min(h, height - y))
    return (x, y, w, h) if w > 0 and h > 0 else None


class SelectionState:
    """Pure drag state machine: press, move, release. No tkinter here."""

    def __init__(self) -> None:
        self.started = False
        self.cancelled = False
        self._x0 = self._y0 = self._x1 = self._y1 = 0

    def start(self, x: int, y: int) -> None:
        self.started = True
        self.cancelled = False
        self._x0, self._y0, self._x1, self._y1 = x, y, x, y

    def update(self, x: int, y: int) -> None:
        if not self.started:
            return
        self._x1, self._y1 = x, y

    def current(self) -> Optional[Rect]:
        if not self.started or self.cancelled:
            return None
        return normalize_rect(self._x0, self._y0, self._x1, self._y1)

    def cancel(self) -> None:
        self.cancelled = True

    def finish(self) -> Optional[Rect]:
        """The released rect, or None for a cancelled or too small drag."""
        rect = self.current()
        if rect is None:
            return None
        _, _, w, h = rect
        return rect if w >= MIN_SELECTION and h >= MIN_SELECTION else None


class AreaSelector:
    """Fullscreen overlay that returns the dragged rectangle, or None.

    tk is the tkinter module, injectable so tests can drive the drag without
    a display. select() blocks until release or Escape.
    """

    def __init__(self, tk=None):
        self._tk = tk
        self._state = SelectionState()
        self._rect_id = None
        self._label_id = None

    def select(self) -> Optional[Rect]:
        tk = self._tk
        if tk is None:
            try:
                import tkinter
                tk = tkinter
            except Exception as exc:
                raise AreaSelectUnavailable(f"tkinter is not available: {exc}")
        try:
            root = tk.Tk()
        except Exception as exc:
            raise AreaSelectUnavailable(f"cannot open an overlay window: {exc}")
        root.title("KAZ: drag to select an area, Escape to cancel")
        root.attributes("-fullscreen", True)
        root.attributes("-topmost", True)
        try:
            root.attributes("-alpha", 0.25)
        except Exception:
            pass  # alpha is not supported on every window manager
        root.configure(background="black", cursor="crosshair")
        try:
            root.focus_force()
        except Exception:
            pass
        canvas = tk.Canvas(root, highlightthickness=0)
        canvas.pack(fill="both", expand=True)
        width, height = root.winfo_screenwidth(), root.winfo_screenheight()

        def on_press(event):
            self._state.start(event.x, event.y)
            self._rect_id = canvas.create_rectangle(
                event.x, event.y, event.x, event.y, outline="white", width=2)
            self._label_id = canvas.create_text(
                event.x, event.y - 12, text="", fill="white", anchor="sw")

        def on_drag(event):
            self._state.update(event.x, event.y)
            rect = self._state.current()
            if rect is None or self._rect_id is None:
                return
            x, y, w, h = rect
            canvas.coords(self._rect_id, x, y, x + w, y + h)
            if self._label_id is not None:
                canvas.itemconfig(self._label_id, text=f"{w} x {h}")
                canvas.coords(self._label_id, x, max(y - 12, 12))

        def on_release(_event):
            root.destroy()

        def on_escape(_event):
            self._state.cancel()
            root.destroy()

        root.bind("<ButtonPress-1>", on_press)
        root.bind("<B1-Motion>", on_drag)
        root.bind("<ButtonRelease-1>", on_release)
        root.bind("<Escape>", on_escape)
        root.mainloop()
        rect = self._state.finish()
        return clamp_rect(rect, width, height) if rect is not None else None


def select_area(selector: Optional[Callable[[], Optional[Rect]]] = None) -> Optional[Rect]:
    """Show the drag overlay and return the selected rect, or None.

    selector overrides the overlay (tests, or a future native picker). Any
    failure to show the overlay is None, never an exception to the caller.
    """
    try:
        if selector is not None:
            return selector()
        return AreaSelector().select()
    except (AreaSelectUnavailable, Exception):
        return None
