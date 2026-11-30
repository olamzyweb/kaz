# Integration notes: copilot HUD events and area-select drag (phase 3)

What this change delivers, and what the integration agent still has to wire.
Nothing here is committed; the integration agent handles the commit and PR.

## 1. HUD always-on-top and compact events: done, no wiring needed

The copilot already sent `{"type": "copilot", "always_on_top": bool}` and
`{"type": "copilot", "compact": bool}` over the HUD socket and the HUD
ignored them. Both sides are now handled:

- `ui/main.js`: `emit()` routes copilot events to `applyCopilotEvent()`,
  which calls `win.setAlwaysOnTop(value, "screen-saver")` and, for compact,
  resizes the window to 200x64 (`COMPACT_W`/`COMPACT_H`) and re-centres it
  with `placeWindow()`. The event is then forwarded to the renderer.
  Leaving compact restores the 560x300 window. Both directions work.
- `ui/renderer/app.js`: a copilot event with a boolean `compact` toggles
  `pill[data-compact]` and `body.compact`, hides the reply card, the Ask
  panel and the typing box, and re-reports the window shape.
- `ui/renderer/style.css`: compact rules hide the body, waveform, chip,
  hint, music and type controls, leaving the orb only. The compact pill is
  a drag handle (`-webkit-app-region: drag`), so it can be moved anywhere.
- `app/copilot/overlay.py`: `set_compact()` and `set_always_on_top()` are
  unchanged in shape. New: `sync_state()` re-sends both flags, for use
  after a HUD restart, because the HUD forgets copilot state on restart.

Config flag: none. No config change is needed for this feature. If a
default compact state is ever wanted, the natural home is a
`copilot.compact_default: false` key under the existing `copilot:` block in
`config/config.yaml`, read in `app/copilot/session.py` and applied with
`overlay.set_compact()` at session start. That key does not exist yet and
nothing reads it; do not add it unless the default is actually wanted.

## 2. Area-select drag: built, needs a trigger

- `app/copilot/area_select.py` (new): `AreaSelector` shows a fullscreen
  Tkinter overlay (dimmed, crosshair cursor, live `W x H` label). Drag
  draws the rectangle; release returns `(x, y, w, h)`; Escape cancels.
  Pure helpers: `normalize_rect()` (any drag direction), `clamp_rect()`
  (clip to screen), `SelectionState` (press/move/release state machine).
  `select_area()` wraps it and returns None instead of raising when no
  overlay can be shown (no tkinter, no display).
- `app/copilot/screen.py`: `ScreenAssist.describe_selected_area(question,
  selector=None)` runs the drag, passes the rect to the existing
  `capture_area()`, and answers from the cropped image with the existing
  `describe()`. No second capture path: the crop still goes through the
  portal screenshot plus ffmpeg. In `off` mode it returns "" without ever
  showing the overlay. The blocking drag runs in a thread so the audio
  loop keeps going.

How to invoke it (not wired yet, this is the integration job):

```python
answer = await session.screen_assist.describe_selected_area("What is the error here?")
```

or, for a custom trigger that already has a rect:

```python
from app.copilot.area_select import select_area
from app.copilot.screen import capture_area
rect = select_area()
shot = capture_area(rect) if rect else None
```

Suggested triggers, pick one: a hotkey in `app/desktop/hotkey.py` (next to
the Super+I copilot launch), or a new `area` action on the copilot tool in
`app/tools/copilot.py` that calls `describe_selected_area()` with the last
asked question. Do not call it from the transcription hot path: the drag
is a deliberate user gesture and blocks until release or Escape.

New dependencies: none. Tkinter is stdlib; ffmpeg was already required
by `capture_area()`.

## 3. What is unverified

- Live HUD behaviour: there is no Electron runtime in this environment.
  The main-process and renderer changes pass `node --check`, and the event
  payloads are covered by tests, but the actual always-on-top window
  level, the compact resize, and the drag handle have not been seen on a
  real desktop. Verify on Fedora with the HUD running: send a compact
  event, then an un-compact event, then toggle always-on-top both ways.
- Live drag overlay: the drag flow is tested against a fake tkinter
  module, not a real display. Verify on Fedora that the overlay appears,
  the rectangle draws while dragging, and the answer comes back from the
  selected area.
