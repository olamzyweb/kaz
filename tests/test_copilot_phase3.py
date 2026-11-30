"""Tests for Interview Copilot phase 3: HUD always-on-top and compact events,
and the area-select drag UI wired to capture_area. No display, no Electron,
no network: the HUD side is covered by the event payloads the overlay sends,
and the drag UI runs against a fake tkinter module."""
import pytest

from app.copilot.area_select import (
    AreaSelector,
    AreaSelectUnavailable,
    SelectionState,
    clamp_rect,
    normalize_rect,
    select_area,
)
from app.copilot.overlay import CopilotOverlay
from app.copilot.screen import ScreenAssist


# ---- overlay: copilot events sent to the HUD ----
class FakeOverlay:
    def show(self, state, text=""):
        pass

    def hide(self):
        pass


def _recorded_send(monkeypatch):
    sent = []

    def fake_send(event):
        sent.append(event)
        return True

    monkeypatch.setattr("app.ui.bridge.send", fake_send)
    return sent


def test_overlay_compact_event_both_directions(monkeypatch):
    sent = _recorded_send(monkeypatch)
    overlay = CopilotOverlay(overlay=FakeOverlay())
    assert overlay.set_compact(True) is True
    assert overlay.compact is True
    assert overlay.set_compact(False) is True
    assert overlay.compact is False
    assert sent == [
        {"type": "copilot", "compact": True},
        {"type": "copilot", "compact": False},
    ]


def test_overlay_always_on_top_event_both_directions(monkeypatch):
    sent = _recorded_send(monkeypatch)
    overlay = CopilotOverlay(overlay=FakeOverlay())
    assert overlay.set_always_on_top(False) is True
    assert overlay.always_on_top is False
    assert overlay.set_always_on_top(True) is True
    assert overlay.always_on_top is True
    assert sent == [
        {"type": "copilot", "always_on_top": False},
        {"type": "copilot", "always_on_top": True},
    ]


def test_overlay_sync_state_resends_both(monkeypatch):
    sent = _recorded_send(monkeypatch)
    overlay = CopilotOverlay(overlay=FakeOverlay())
    overlay.set_compact(True)
    overlay.set_always_on_top(False)
    sent.clear()
    assert overlay.sync_state() is True
    assert sent == [
        {"type": "copilot", "compact": True},
        {"type": "copilot", "always_on_top": False},
    ]


def test_overlay_event_when_hud_down(monkeypatch):
    monkeypatch.setattr("app.ui.bridge.send", lambda event: False)
    overlay = CopilotOverlay(overlay=FakeOverlay())
    assert overlay.set_compact(True) is False
    assert overlay.compact is True  # state is kept even when undelivered
    assert overlay.sync_state() is False


# ---- rect helpers ----
def test_normalize_rect_any_drag_direction():
    assert normalize_rect(10, 20, 110, 90) == (10, 20, 100, 70)
    assert normalize_rect(110, 90, 10, 20) == (10, 20, 100, 70)
    assert normalize_rect(110, 20, 10, 90) == (10, 20, 100, 70)
    assert normalize_rect(50, 50, 50, 50) == (50, 50, 0, 0)


def test_clamp_rect_to_screen():
    assert clamp_rect((10, 20, 100, 70), 1920, 1080) == (10, 20, 100, 70)
    assert clamp_rect((1900, 1000, 100, 100), 1920, 1080) == (1900, 1000, 20, 80)
    assert clamp_rect((-50, -20, 100, 70), 1920, 1080) == (0, 0, 100, 70)
    assert clamp_rect((2000, 0, 100, 70), 1920, 1080) is None
    assert clamp_rect((10, 20, 0, 0), 1920, 1080) is None


# ---- drag state machine ----
def test_selection_state_drag_down_right():
    state = SelectionState()
    state.start(10, 20)
    state.update(110, 90)
    assert state.current() == (10, 20, 100, 70)
    assert state.finish() == (10, 20, 100, 70)


def test_selection_state_drag_up_left():
    state = SelectionState()
    state.start(110, 90)
    state.update(10, 20)
    assert state.finish() == (10, 20, 100, 70)


def test_selection_state_click_is_not_a_selection():
    state = SelectionState()
    state.start(50, 50)
    state.update(51, 51)
    assert state.finish() is None


def test_selection_state_cancel():
    state = SelectionState()
    state.start(10, 20)
    state.update(110, 90)
    state.cancel()
    assert state.finish() is None


def test_selection_state_update_before_start_ignored():
    state = SelectionState()
    state.update(110, 90)
    assert state.finish() is None


# ---- drag overlay against a fake tkinter module ----
class _FakeEvent:
    def __init__(self, x, y):
        self.x, self.y = x, y


class _FakeCanvas:
    def __init__(self):
        self.rects = {}
        self.labels = {}
        self._next = 1

    def pack(self, **kwargs):
        pass

    def create_rectangle(self, x0, y0, x1, y1, **kwargs):
        ident = self._next
        self._next += 1
        self.rects[ident] = (x0, y0, x1, y1)
        return ident

    def coords(self, ident, *args):
        self.rects[ident] = args

    def create_text(self, x, y, **kwargs):
        ident = self._next
        self._next += 1
        self.labels[ident] = ""
        return ident

    def itemconfig(self, ident, **kwargs):
        self.labels[ident] = kwargs.get("text", "")


class _FakeRoot:
    def __init__(self, script):
        self.script = script
        self.bindings = {}
        self.canvas = _FakeCanvas()

    def title(self, text):
        pass

    def attributes(self, *args):
        pass

    def configure(self, **kwargs):
        pass

    def focus_force(self):
        pass

    def bind(self, name, fn):
        self.bindings[name] = fn

    def winfo_screenwidth(self):
        return 1920

    def winfo_screenheight(self):
        return 1080

    def destroy(self):
        pass

    def mainloop(self):
        for name, x, y in self.script:
            self.bindings[name](_FakeEvent(x, y))


class _FakeTk:
    def __init__(self, script):
        self.script = script
        self.root = None

    def Tk(self):
        self.root = _FakeRoot(self.script)
        return self.root

    def Canvas(self, root, **kwargs):
        return root.canvas


def _drag_script(press, drag, release):
    return [
        ("<ButtonPress-1>", press[0], press[1]),
        ("<B1-Motion>", drag[0], drag[1]),
        ("<ButtonRelease-1>", release[0], release[1]),
    ]


def test_area_selector_drag_returns_rect():
    tk = _FakeTk(_drag_script((100, 200), (300, 400), (300, 400)))
    assert AreaSelector(tk=tk).select() == (100, 200, 200, 200)
    assert tk.root.canvas.rects[1] == (100, 200, 300, 400)
    assert tk.root.canvas.labels[2] == "200 x 200"


def test_area_selector_reverse_drag():
    tk = _FakeTk(_drag_script((300, 400), (100, 200), (100, 200)))
    assert AreaSelector(tk=tk).select() == (100, 200, 200, 200)


def test_area_selector_escape_cancels():
    tk = _FakeTk([
        ("<ButtonPress-1>", 100, 200),
        ("<B1-Motion>", 300, 400),
        ("<Escape>", 0, 0),
    ])
    assert AreaSelector(tk=tk).select() is None


def test_area_selector_click_selects_nothing():
    tk = _FakeTk(_drag_script((50, 50), (51, 51), (51, 51)))
    assert AreaSelector(tk=tk).select() is None


def test_area_selector_clamps_to_screen():
    tk = _FakeTk(_drag_script((1900, 1000), (2100, 1200), (2100, 1200)))
    assert AreaSelector(tk=tk).select() == (1900, 1000, 20, 80)


def test_select_area_unavailable_returns_none():
    class _BrokenTk:
        def Tk(self):
            raise Exception("no display")

    with pytest.raises(AreaSelectUnavailable):
        AreaSelector(tk=_BrokenTk()).select()
    assert select_area(selector=lambda: None) is None
    assert select_area(selector=lambda: (5, 5, 10, 10)) == (5, 5, 10, 10)


# ---- selected area flows into capture_area and answers ----
@pytest.mark.asyncio
async def test_describe_selected_area_answers_from_rect(monkeypatch, tmp_path):
    shot = tmp_path / "shot-area.png"
    shot.write_bytes(b"fake-png")
    seen = {}

    def fake_capture(rect):
        seen["rect"] = rect
        return shot

    monkeypatch.setattr("app.copilot.screen.capture_area", fake_capture)

    async def fake_describe(self, question, image_path):
        seen["question"] = question
        seen["image"] = image_path
        return "The error is a missing import."

    monkeypatch.setattr(ScreenAssist, "describe", fake_describe)
    assist = ScreenAssist(mode="smart")
    answer = await assist.describe_selected_area(
        "What is the error here?", selector=lambda: (10, 20, 100, 70))
    assert answer == "The error is a missing import."
    assert seen["rect"] == (10, 20, 100, 70)
    assert seen["image"] == shot
    assert "error" in seen["question"]


@pytest.mark.asyncio
async def test_describe_selected_area_cancel_returns_empty(monkeypatch):
    called = []
    monkeypatch.setattr("app.copilot.screen.capture_area",
                        lambda rect: called.append(rect) or None)
    assist = ScreenAssist(mode="smart")
    assert await assist.describe_selected_area("What is this?", selector=lambda: None) == ""
    assert called == []


@pytest.mark.asyncio
async def test_describe_selected_area_capture_failure_returns_empty(monkeypatch):
    monkeypatch.setattr("app.copilot.screen.capture_area", lambda rect: None)
    assist = ScreenAssist(mode="smart")
    assert await assist.describe_selected_area(
        "What is this?", selector=lambda: (10, 20, 100, 70)) == ""


@pytest.mark.asyncio
async def test_describe_selected_area_off_mode_never_selects():
    called = []
    assist = ScreenAssist(mode="off")
    assert await assist.describe_selected_area(
        "What is this?", selector=lambda: called.append(True) or (10, 20, 100, 70)) == ""
    assert called == []
