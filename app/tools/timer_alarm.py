"""Timer and Alarm Manager for KAZ AI."""
from __future__ import annotations

import asyncio
import datetime
import re
import shutil
import subprocess
import time
from pydantic import BaseModel
from typing import Dict, List, Optional

class ActiveTimer:
    def __init__(self, timer_id: int, label: str, duration_sec: int, task: asyncio.Task, target_time: datetime.datetime):
        self.timer_id = timer_id
        self.label = label
        self.duration_sec = duration_sec
        self.task = task
        self.target_time = target_time
        self.is_alarm = False

_default_tts = None
_default_overlay = None

def set_defaults(tts, overlay) -> None:
    """Shared voice/HUD handles so timers announce themselves however they were created (voice, LLM tool, fast path)."""
    global _default_tts, _default_overlay
    _default_tts, _default_overlay = tts, overlay
_active_timers: Dict[int, ActiveTimer] = {}

def parse_timer_seconds(text: str) -> int | None:
    text = text.lower()
    secs = 0
    m_h = re.search(r'(\d+)\s*(?:hour|hr|hours|hrs)', text)
    m_m = re.search(r'(\d+)\s*(?:minute|min|minutes|mins)', text)
    m_s = re.search(r'(\d+)\s*(?:second|sec|seconds|secs)', text)
    if m_h: secs += int(m_h.group(1)) * 3600
    if m_m: secs += int(m_m.group(1)) * 60
    if m_s: secs += int(m_s.group(1))
    return secs if secs > 0 else None

def parse_alarm_time(text: str) -> tuple[datetime.datetime, str] | None:
    text = text.lower()
    # Match time formats e.g. 7:30 am, 7 am, 18:30, 6:30 pm, at 7
    m = re.search(r'(\d{1,2})(?::(\d{2}))?\s*(am|pm)?', text)
    if not m:
        return None
    hr = int(m.group(1))
    minute = int(m.group(2)) if m.group(2) else 0
    ampm = m.group(3)
    if ampm == 'pm' and hr < 12: hr += 12
    elif ampm == 'am' and hr == 12: hr = 0

    now = datetime.datetime.now()
    target = now.replace(hour=hr, minute=minute, second=0, microsecond=0)
    if target <= now:
        target += datetime.timedelta(days=1)

    time_str = target.strftime('%I:%M %p').lstrip('0')
    return target, time_str

_DB_OVERRIDE = None  # tests point this at a temp database

def _db():
    from app.memory.database import get_db
    return get_db(_DB_OVERRIDE)

def _db_insert(kind: str, label: str, target_ts: float, duration_s: int) -> int:
    conn = _db()
    try:
        cur = conn.execute("INSERT INTO timers (kind, label, target_ts, duration_s) VALUES (?, ?, ?, ?)",
                           (kind, label, target_ts, duration_s))
        conn.commit()
        return cur.lastrowid
    finally:
        conn.close()

def _db_finish(timer_id: int, status: str) -> None:
    conn = _db()
    try:
        conn.execute("UPDATE timers SET status = ? WHERE id = ? AND status = 'active'", (status, timer_id))
        conn.commit()
    finally:
        conn.close()

async def _sleep_until(target_ts: float) -> None:
    """Wall-clock sleep: asyncio.sleep stops counting while the laptop is suspended, so re-check the real time."""
    while True:
        remaining = target_ts - time.time()
        if remaining <= 0:
            return
        await asyncio.sleep(min(remaining, 15))

async def _on_timer_expired(timer_id: int, label: str, is_alarm: bool, tts=None, overlay=None):
    from app.audio.sounds import play_sound
    from app.ui.bridge import send_timer_remove
    tts, overlay = tts or _default_tts, overlay or _default_overlay
    send_timer_remove(timer_id)
    _db_finish(timer_id, "done")
    print(f"KAZ [Timer/Alarm]: Boss, {label}!")
    from app.remote.push import notify_nowait
    notify_nowait("Alarm" if is_alarm else "Timer done", f"Boss, {label}!", tag=f"kaz-timer-{timer_id}")
    if overlay:
        overlay.update("Alarm Ringing" if is_alarm else "Timer Complete", f"Boss, {label}!")

    if tts:
        await play_sound("alert")
        msg = f"Boss, your {label} is ringing!" if is_alarm else f"Boss, your {label} is done!"
        await tts.speak(msg)
    else:
        await play_sound("alert")

    _active_timers.pop(timer_id, None)

class SetTimerArgs(BaseModel):
    duration_str: str
    label: Optional[str] = None

class SetAlarmArgs(BaseModel):
    time_str: str
    label: Optional[str] = None

def _schedule(timer_id: int, label: str, target_ts: float, duration_s: int, is_alarm: bool, tts=None, overlay=None) -> None:
    async def _runner():
        await _sleep_until(target_ts)
        await _on_timer_expired(timer_id, label, is_alarm=is_alarm, tts=tts, overlay=overlay)

    task = asyncio.create_task(_runner())
    obj = ActiveTimer(timer_id, label, duration_s, task, datetime.datetime.fromtimestamp(target_ts))
    obj.is_alarm = is_alarm
    _active_timers[timer_id] = obj
    if not is_alarm:  # alarms do not hold the island open; timers show a live countdown
        from app.ui.bridge import send_timer_add
        send_timer_add(timer_id, label, duration_s, target_ts, alarm=False)

async def set_timer_tool(args: SetTimerArgs, tts=None, overlay=None):
    secs = parse_timer_seconds(args.duration_str)
    if not secs:
        return False, "Could not determine timer duration. Please specify minutes or seconds."

    label = args.label or args.duration_str
    target_ts = time.time() + secs
    timer_id = _db_insert("timer", label, target_ts, secs)
    _schedule(timer_id, label, target_ts, secs, False, tts, overlay)
    return True, f"Timer set for {args.duration_str}, Boss."

async def set_alarm_tool(args: SetAlarmArgs, tts=None, overlay=None):
    parsed = parse_alarm_time(args.time_str)
    if not parsed:
        return False, "Could not understand the alarm time. Please specify e.g. 7:00 AM or 6:30 PM."

    target_dt, time_formatted = parsed
    label = f"alarm for {time_formatted}"
    if args.label:
        label += f" ({args.label})"
    target_ts = target_dt.timestamp()
    secs = max(1, int(target_ts - time.time()))

    timer_id = _db_insert("alarm", label, target_ts, secs)
    _schedule(timer_id, label, target_ts, secs, True, tts, overlay)
    return True, f"Alarm set for {time_formatted}, Boss."

def resync_hud() -> None:
    """Re-send running timers to a freshly started HUD (it forgets everything when it is stopped)."""
    from app.ui.bridge import send_timer_clear, send_timer_add
    send_timer_clear()
    for t in _active_timers.values():
        if not t.is_alarm:
            send_timer_add(t.timer_id, t.label, t.duration_sec, t.target_time.timestamp(), alarm=False)

LATE_RING_WINDOW_S = 600  # an alarm that came due this recently while we were down still rings

async def restore_timers(tts=None, overlay=None) -> int:
    """Reload active timers/alarms after a daemon restart or reboot."""
    from app.desktop.notifications import notify
    conn = _db()
    try:
        rows = conn.execute("SELECT id, kind, label, target_ts, duration_s FROM timers WHERE status = 'active'").fetchall()
    finally:
        conn.close()
    restored = 0
    now = time.time()
    for r in rows:
        is_alarm = r["kind"] == "alarm"
        overdue = now - r["target_ts"]
        if overdue > LATE_RING_WINDOW_S:
            _db_finish(r["id"], "missed")
            notify("Missed " + r["kind"], f"{r['label']} came due {int(overdue // 60)} minutes ago while KAZ was off.")
            continue
        _schedule(r["id"], r["label"], r["target_ts"], r["duration_s"] or 1, is_alarm, tts, overlay)
        restored += 1
    return restored

def list_active_timers() -> str:
    if not _active_timers:
        return "No active timers or alarms."
    lines = []
    now = datetime.datetime.now()
    for t in _active_timers.values():
        rem_sec = max(0, int((t.target_time - now).total_seconds()))
        kind = "Alarm" if t.is_alarm else "Timer"
        lines.append(f"#{t.timer_id} {kind}: {t.label} (Remaining: {rem_sec // 60}m {rem_sec % 60}s)")
    return "\n".join(lines)


class CancelTimersArgs(BaseModel):
    scope: str = "all"  # all, timers, alarms

async def cancel_timers(args: CancelTimersArgs):
    """Cancel active timers and/or alarms (and clear them from the HUD)."""
    from app.ui.bridge import send_timer_remove
    scope = args.scope.lower().strip()
    want_alarms = scope in ("all", "") or scope.startswith("alarm")
    want_timers = scope in ("all", "") or scope.startswith("timer")
    cancelled_alarms = cancelled_timers = 0
    for tid, t in list(_active_timers.items()):
        if t.is_alarm and not want_alarms:
            continue
        if not t.is_alarm and not want_timers:
            continue
        t.task.cancel()
        _active_timers.pop(tid, None)
        _db_finish(tid, "cancelled")
        send_timer_remove(tid)
        if t.is_alarm:
            cancelled_alarms += 1
        else:
            cancelled_timers += 1
    if want_timers:
        from app.ui.bridge import send_timer_clear
        send_timer_clear()  # also purges any stale countdown the HUD still shows
    total = cancelled_alarms + cancelled_timers
    if not total:
        return True, "You have no active alarms or timers."
    parts = []
    if cancelled_alarms:
        parts.append(f"{cancelled_alarms} alarm{'s' if cancelled_alarms != 1 else ''}")
    if cancelled_timers:
        parts.append(f"{cancelled_timers} timer{'s' if cancelled_timers != 1 else ''}")
    return True, f"Done, I cancelled {' and '.join(parts)}."
