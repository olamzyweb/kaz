"""Calendar and Schedule Store — SQLite backend for events and meetings."""
from __future__ import annotations
import datetime
import shutil
import subprocess
from pathlib import Path
from app.memory.database import get_db

def _init_calendar_db():
    conn = get_db()
    conn.execute("""
        CREATE TABLE IF NOT EXISTS calendar_events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            description TEXT DEFAULT '',
            start_time TEXT NOT NULL,
            end_time TEXT DEFAULT '',
            location TEXT DEFAULT '',
            reminder_minutes INTEGER DEFAULT 15,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    conn.commit()

_init_calendar_db()

def _ensure_reminded_column():
    """Older databases predate the `reminded` flag (added so the scheduler never re-fires the same reminder)."""
    conn = get_db()
    cols = [r[1] for r in conn.execute("PRAGMA table_info(calendar_events)").fetchall()]
    if "reminded" not in cols:
        conn.execute("ALTER TABLE calendar_events ADD COLUMN reminded INTEGER DEFAULT 0")
        conn.commit()

_ensure_reminded_column()

def parse_event_datetime(text: str) -> datetime.datetime | None:
    """Best-effort parse of the free-text `start_time` TMB or the LLM wrote ("Today at 3 PM", "tomorrow 9am",
    "2026-09-26 15:00", ...) into a real datetime, so the reminder scheduler knows exactly when to fire. Returns
    None if it genuinely can't be parsed — callers must treat that as "no reminder possible", never guess."""
    from dateutil import parser as dateutil_parser
    now = datetime.datetime.now()
    t = text.strip().lower()
    base_date = now.date()
    if "tomorrow" in t:
        base_date = now.date() + datetime.timedelta(days=1)
        t = t.replace("tomorrow", "").strip()
    elif "today" in t:
        t = t.replace("today", "").strip()
    if not t:
        return None   # just "today"/"tomorrow" with no time at all: nothing to schedule a reminder against
    default = datetime.datetime.combine(base_date, datetime.time(0, 0))
    try:
        return dateutil_parser.parse(t, default=default, fuzzy=True)
    except Exception:
        return None

def notify_calendar(title: str, start_time: str, body: str = ""):
    from app.desktop.notifications import notify
    notify(f"Calendar: {title}", f"Time: {start_time} {body}".strip(), urgency="critical")
    if shutil.which("paplay"):
        try:
            sound = "/usr/share/sounds/freedesktop/stereo/alarm-clock-elapsed.oga"
            if not Path(sound).exists():
                sound = "/usr/share/sounds/freedesktop/stereo/complete.oga"
            if Path(sound).exists():
                subprocess.Popen(["paplay", sound], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except Exception:
            pass

class CalendarStore:
    def add_event(self, title: str, start_time: str, description: str = "", location: str = "") -> int:
        conn = get_db()
        cur = conn.execute(
            "INSERT INTO calendar_events(title, description, start_time, location) VALUES (?,?,?,?)",
            (title, description, start_time, location)
        )
        conn.commit()
        event_id = cur.lastrowid
        notify_calendar(title, start_time, f"Location: {location or 'N/A'}")
        return event_id

    def get_today_events(self) -> list[dict]:
        conn = get_db()
        today_str = datetime.date.today().isoformat()
        cur = conn.execute(
            "SELECT * FROM calendar_events WHERE start_time LIKE ? OR start_time >= ? ORDER BY start_time ASC",
            (f"{today_str}%", today_str)
        )
        return [dict(r) for r in cur.fetchall()]

    def get_all_upcoming(self, limit: int = 20) -> list[dict]:
        conn = get_db()
        cur = conn.execute("SELECT * FROM calendar_events ORDER BY id DESC LIMIT ?", (limit,))
        return [dict(r) for r in cur.fetchall()]

    def delete_event(self, event_id: int):
        conn = get_db()
        conn.execute("DELETE FROM calendar_events WHERE id=?", (event_id,))
        conn.commit()

    def update_event_time(self, event_id: int, start_time: str):
        conn = get_db()
        conn.execute("UPDATE calendar_events SET start_time=? WHERE id=?", (start_time, event_id))
        conn.commit()

    def update_latest_event_time(self, start_time: str) -> str:
        conn = get_db()
        cur = conn.execute("SELECT id, title FROM calendar_events ORDER BY id DESC LIMIT 1")
        row = cur.fetchone()
        if row:
            e_id, title = row[0], row[1]
            conn.execute("UPDATE calendar_events SET start_time=? WHERE id=?", (start_time, e_id))
            conn.commit()
            notify_calendar(title, start_time, "Reminder time updated.")
            return title
        return ""

    def get_unreminded(self) -> list[dict]:
        conn = get_db()
        cur = conn.execute("SELECT * FROM calendar_events WHERE reminded = 0 OR reminded IS NULL")
        return [dict(r) for r in cur.fetchall()]

    def mark_reminded(self, event_id: int):
        conn = get_db()
        conn.execute("UPDATE calendar_events SET reminded = 1 WHERE id = ?", (event_id,))
        conn.commit()

    def clear_today_events(self) -> int:
        conn = get_db()
        today_str = datetime.date.today().isoformat()
        cur = conn.execute(
            "DELETE FROM calendar_events WHERE start_time LIKE ? OR start_time >= ?",
            (f"{today_str}%", today_str)
        )
        conn.commit()
        return cur.rowcount

    def clear_all_events(self) -> int:
        conn = get_db()
        cur = conn.execute("DELETE FROM calendar_events")
        conn.commit()
        return cur.rowcount

async def _fire_reminder(event: dict):
    from app.remote.push import notify
    title, when, loc = event["title"], event.get("start_time", ""), event.get("location", "")
    where = f" at {loc}" if loc else ""
    msg = f"{title}{where}, {when}"
    notify_calendar(title, when, f"Location: {loc or 'N/A'}")   # local HUD/overlay notice, same as on creation
    await notify("Upcoming event", msg, tag=f"kaz-calendar-{event['id']}")

async def watch_calendar_reminders(poll_seconds: float = 60.0):
    """Runs forever: the only place that actually fires a calendar reminder at the right time — previously an event
    was only ever announced once, at creation, never again when it was actually about to start."""
    import asyncio
    import logging
    log = logging.getLogger("kaz-ai.calendar")
    store = CalendarStore()
    while True:
        await asyncio.sleep(poll_seconds)
        try:
            now = datetime.datetime.now()
            for event in store.get_unreminded():
                when = parse_event_datetime(event.get("start_time", ""))
                if when is None:
                    continue   # can't schedule what we can't parse; leave it unreminded rather than guess
                lead = datetime.timedelta(minutes=event.get("reminder_minutes") or 15)
                if now < when - lead:
                    continue   # not due yet
                store.mark_reminded(event["id"])
                if now > when + datetime.timedelta(hours=2):
                    continue   # the daemon was off / asleep through it: too stale to announce now, just stop tracking it
                await _fire_reminder(event)
        except Exception:
            log.exception("Calendar reminder check failed")
