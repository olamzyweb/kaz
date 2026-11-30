"""Parse a spoken voice note into a task title and an optional due date.

Pure stdlib, no network, no model calls. Only a date or time the speaker
actually stated is returned. When no date is stated, due is None and the
caller must not invent one.
"""
from __future__ import annotations

import calendar
import re
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta

_MONTHS = {
    "january": 1, "february": 2, "march": 3, "april": 4, "may": 5, "june": 6,
    "july": 7, "august": 8, "september": 9, "october": 10, "november": 11,
    "december": 12, "jan": 1, "feb": 2, "mar": 3, "apr": 4, "jun": 6,
    "jul": 7, "aug": 8, "sep": 9, "sept": 9, "oct": 10, "nov": 11, "dec": 12,
}
_MONTH_NAMES = "|".join(sorted(_MONTHS, key=len, reverse=True))
_WEEKDAYS = {
    "monday": 0, "tuesday": 1, "wednesday": 2, "thursday": 3,
    "friday": 4, "saturday": 5, "sunday": 6,
}
_WEEKDAY_NAMES = "|".join(_WEEKDAYS)

_PREFIXES = (
    r"please\s+remind\s+me\s+to",
    r"remind\s+me\s+to",
    r"remind\s+me",
    r"remember\s+to",
    r"remember",
    r"note\s+to\s+self\s+to",
    r"note\s+to\s+self",
    r"add\s+a\s+task\s+to",
    r"add\s+a\s+task",
    r"create\s+a\s+task\s+to",
    r"create\s+a\s+reminder\s+to",
    r"set\s+a\s+reminder\s+to",
    r"set\s+a\s+reminder",
    r"new\s+task\s*:\s*",
    r"task\s*:\s*",
    r"i\s+need\s+to",
    r"i\s+have\s+to",
)


@dataclass
class ParsedNote:
    title: str
    due: datetime | None
    due_has_time: bool
    raw: str

    def due_iso(self) -> str | None:
        """ISO 8601 for the tasks store: date only, or date plus time."""
        if self.due is None:
            return None
        if self.due_has_time:
            return self.due.strftime("%Y-%m-%dT%H:%M:00")
        return self.due.strftime("%Y-%m-%d")


def _overlaps(span, spans) -> bool:
    return any(span[0] < end and start < span[1] for start, end in spans)


def _next_weekday(now: datetime, weekday: int, include_today: bool) -> date:
    ahead = (weekday - now.weekday()) % 7
    if ahead == 0 and not include_today:
        ahead = 7
    return (now + timedelta(days=ahead)).date()


def _month_day(year: int, month: int, day: int) -> date:
    day = min(day, calendar.monthrange(year, month)[1])
    return date(year, month, day)


def _parse_time(hour: int, minute: int, ampm: str | None) -> time:
    if ampm == "pm" and hour < 12:
        hour += 12
    if ampm == "am" and hour == 12:
        hour = 0
    return time(hour % 24, minute)


def _find_date_time(text: str, now: datetime) -> tuple[date | None, time | None, bool, list]:
    """Scan for stated dates and times. Returns (due date, due time, has time, spans to strip)."""
    spans: list[tuple[int, int]] = []
    due_date: date | None = None
    due_time: time | None = None
    has_time = False

    def claim(m, kind, value):
        nonlocal due_date, due_time, has_time
        if _overlaps(m.span(), spans):
            return
        spans.append(m.span())
        if kind == "date" and due_date is None:
            due_date = value
        elif kind == "time" and due_time is None:
            due_time, has_time = value, True

    # Relative durations: "in 3 days", "in 2 hours".
    for m in re.finditer(r"\bin\s+(\d+)\s+(days?|weeks?|hours?|minutes?)\b", text, re.IGNORECASE):
        n, unit = int(m.group(1)), m.group(2).lower()
        if unit.startswith("day"):
            claim(m, "date", (now + timedelta(days=n)).date())
        elif unit.startswith("week"):
            claim(m, "date", (now + timedelta(weeks=n)).date())
        elif unit.startswith("hour"):
            claim(m, "time", (now + timedelta(hours=n)).time().replace(second=0, microsecond=0))
        elif unit.startswith("minute"):
            claim(m, "time", (now + timedelta(minutes=n)).time().replace(second=0, microsecond=0))

    # Named month dates: "5 December", "December 5th", "5th of December 2026".
    month_pat = (
        r"\b(?:on\s+|by\s+|for\s+)?"
        r"(?:(\d{1,2})(?:st|nd|rd|th)?\s+(?:of\s+)?(" + _MONTH_NAMES + r")"
        r"|(" + _MONTH_NAMES + r")\s+(\d{1,2})(?:st|nd|rd|th)?)"
        r"(?:,?\s+(\d{4}))?\b"
    )
    for m in re.finditer(month_pat, text, re.IGNORECASE):
        if m.group(1):
            day, month = int(m.group(1)), _MONTHS[m.group(2).lower()]
        else:
            month, day = _MONTHS[m.group(3).lower()], int(m.group(4))
        year = int(m.group(5)) if m.group(5) else now.year
        candidate = _month_day(year, month, day)
        if not m.group(5) and candidate < now.date():
            candidate = _month_day(year + 1, month, day)
        claim(m, "date", candidate)

    # ISO dates: 2026-12-05.
    for m in re.finditer(r"\b(\d{4})-(\d{2})-(\d{2})\b", text):
        try:
            claim(m, "date", date(int(m.group(1)), int(m.group(2)), int(m.group(3))))
        except ValueError:
            pass

    # Weekdays: "Friday", "this Friday", "next Friday".
    for m in re.finditer(
        r"\b(?:on\s+|by\s+|for\s+)?(?:(this|next)\s+)?(" + _WEEKDAY_NAMES + r")\b", text, re.IGNORECASE
    ):
        qualifier = (m.group(1) or "").lower()
        weekday = _WEEKDAYS[m.group(2).lower()]
        if qualifier == "next":
            candidate = _next_weekday(now, weekday, include_today=True) + timedelta(days=7)
        elif qualifier == "this":
            candidate = _next_weekday(now, weekday, include_today=True)
        else:
            candidate = _next_weekday(now, weekday, include_today=False)
        claim(m, "date", candidate)

    # Relative days.
    for m in re.finditer(
        r"\b(?:on\s+|by\s+|for\s+)?(day after tomorrow|the day after tomorrow|tomorrow|today|tonight)\b",
        text, re.IGNORECASE,
    ):
        word = m.group(1).lower()
        if "day after" in word:
            claim(m, "date", (now + timedelta(days=2)).date())
        elif word == "tomorrow":
            claim(m, "date", (now + timedelta(days=1)).date())
        else:
            claim(m, "date", now.date())

    # "next week" (Monday of next week), "next month" (same day next month).
    for m in re.finditer(r"\bnext\s+week\b", text, re.IGNORECASE):
        monday = now.date() - timedelta(days=now.weekday()) + timedelta(days=7)
        claim(m, "date", monday)
    for m in re.finditer(r"\bnext\s+month\b", text, re.IGNORECASE):
        year = now.year + (1 if now.month == 12 else 0)
        month = 1 if now.month == 12 else now.month + 1
        claim(m, "date", _month_day(year, month, now.day))

    # Times with am/pm, 24 hour clock, noon, midnight.
    for m in re.finditer(r"\b(?:at\s+|by\s+)?(\d{1,2})(?::(\d{2}))?\s*(am|pm)\b", text, re.IGNORECASE):
        claim(m, "time", _parse_time(int(m.group(1)), int(m.group(2) or 0), m.group(3).lower()))
    for m in re.finditer(r"\b(?:at\s+|by\s+)?([01]?\d|2[0-3]):([0-5]\d)\b", text):
        claim(m, "time", time(int(m.group(1)), int(m.group(2))))
    for m in re.finditer(r"\b(?:at\s+)?noon\b", text, re.IGNORECASE):
        claim(m, "time", time(12, 0))
    for m in re.finditer(r"\b(?:at\s+)?midnight\b", text, re.IGNORECASE):
        claim(m, "time", time(0, 0))

    # Bare hour after at/by, only when no explicit time was found. Spoken
    # "at 5" for a reminder normally means 5pm; 8 to 11 means morning.
    if due_time is None:
        for m in re.finditer(r"\b(?:at|by)\s+(\d{1,2})\b", text, re.IGNORECASE):
            hour = int(m.group(1))
            if hour > 12:
                continue
            claim(m, "time", time(hour + 12 if 1 <= hour <= 7 else hour % 12, 0))
            break

    return due_date, due_time, has_time, spans


def _clean_title(text: str, spans: list) -> str:
    for start, end in sorted(spans, reverse=True):
        text = text[:start] + " " + text[end:]
    text = re.sub(r"\s+", " ", text).strip()
    for prefix in _PREFIXES:
        text = re.sub(r"^" + prefix + r"\s+", "", text, flags=re.IGNORECASE)
        text = re.sub(r"^" + prefix + r"$", "", text, flags=re.IGNORECASE)
    text = re.sub(r"\s+please\s*$", "", text, flags=re.IGNORECASE)
    text = text.strip(" .!").strip()
    return re.sub(r"\s+", " ", text).strip()


def parse_note(text: str, now: datetime | None = None) -> ParsedNote:
    """Turn spoken words into a task title and an optional due date.

    The title keeps the speaker's own words: only command filler
    ("remind me to") and the stated date/time phrase are removed.
    """
    raw = (text or "").strip()
    if not raw:
        raise ValueError("empty voice note")
    now = now or datetime.now()
    due_date, due_time, has_time, spans = _find_date_time(raw, now)

    due: datetime | None = None
    if due_date is not None and due_time is not None:
        due = datetime.combine(due_date, due_time)
    elif due_date is not None:
        due = datetime.combine(due_date, time(0, 0))
    elif due_time is not None:
        due = datetime.combine(now.date(), due_time)
        if due <= now:
            due = due + timedelta(days=1)

    title = _clean_title(raw, spans)
    if not title:
        raise ValueError("no task text in voice note")
    return ParsedNote(title=title, due=due, due_has_time=has_time, raw=raw)
