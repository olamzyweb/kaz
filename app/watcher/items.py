"""Watched items: one deadline or renewal to keep an eye on.

An item is a name, a kind, and a due or expiry date. The config list of
items is the source of truth; live lookups (see lookups.py) only ever
refresh a date, they never replace the list.
"""
from __future__ import annotations

import datetime
import logging
from dataclasses import dataclass

log = logging.getLogger("kaz-ai.watcher")

KINDS = ("domain", "subscription", "grant", "hackathon", "exam", "other")

DEFAULT_WARNING_WINDOWS = [30, 14, 7, 1]

# Example entries only. These are never loaded by default; they exist so
# the config format is obvious. TMB fills in his real items in user config
# (~/.config/kaz-ai/config.yaml). Do not put real domains or dates here.
EXAMPLE_ITEMS = [
    {"name": "example.com", "kind": "domain", "due": "2027-01-15",
     "notes": "EXAMPLE ONLY: renew the domain before this date."},
    {"name": "Example streaming subscription", "kind": "subscription", "due": "2027-02-01",
     "notes": "EXAMPLE ONLY: yearly renewal."},
    {"name": "Example grant application", "kind": "grant", "due": "2027-03-01",
     "url": "https://example.com/grants",
     "notes": "EXAMPLE ONLY: application deadline."},
    {"name": "Example hackathon registration", "kind": "hackathon", "due": "2027-03-10",
     "notes": "EXAMPLE ONLY: registration closes."},
    {"name": "Example exam", "kind": "exam", "due": "2027-04-20",
     "notes": "EXAMPLE ONLY: exam date."},
]


def parse_date(value: object) -> datetime.date | None:
    """Parse a YYYY-MM-DD string (or a date/datetime) into a date, else None."""
    if isinstance(value, datetime.datetime):
        return value.date()
    if isinstance(value, datetime.date):
        return value
    if isinstance(value, str):
        try:
            return datetime.date.fromisoformat(value.strip())
        except ValueError:
            return None
    return None


@dataclass(frozen=True)
class WatchedItem:
    name: str
    kind: str
    due: datetime.date
    url: str = ""
    notes: str = ""

    def days_until(self, today: datetime.date | None = None) -> int:
        today = today or datetime.date.today()
        return (self.due - today).days

    def urgency(self, today: datetime.date | None = None,
                windows: list[int] | None = None) -> str | None:
        """Escalating urgency as the date approaches, else None when far away.

        Returns overdue, critical, urgent, soon, upcoming, or None. The
        bands follow the configured warning windows, smallest first, so a
        custom window list still escalates in the same order.
        """
        days = self.days_until(today)
        if days < 0:
            return "overdue"
        ordered = sorted(windows or DEFAULT_WARNING_WINDOWS)
        if not ordered:
            return None
        if days <= ordered[0]:
            return "critical"
        if len(ordered) > 1 and days <= ordered[1]:
            return "urgent"
        if len(ordered) > 2 and days <= ordered[2]:
            return "soon"
        if days <= ordered[-1]:
            return "upcoming"
        return None

    def label(self, today: datetime.date | None = None) -> str:
        days = self.days_until(today)
        if days < 0:
            when = f"overdue by {-days} day{'s' if days != -1 else ''}"
        elif days == 0:
            when = "due today"
        elif days == 1:
            when = "due tomorrow"
        else:
            when = f"due in {days} days"
        return f"{self.name} ({self.kind}) {when}, {self.due.isoformat()}"

    @classmethod
    def from_dict(cls, raw: object) -> "WatchedItem | None":
        """Build an item from one config entry. Returns None for bad entries."""
        if not isinstance(raw, dict):
            log.warning("Watcher: skipping non-object item: %r", raw)
            return None
        name = raw.get("name")
        due = parse_date(raw.get("due"))
        if not isinstance(name, str) or not name.strip():
            log.warning("Watcher: skipping item with no name: %r", raw)
            return None
        if due is None:
            log.warning("Watcher: skipping item %r with bad due date: %r", name, raw.get("due"))
            return None
        kind = raw.get("kind", "other")
        if kind not in KINDS:
            log.warning("Watcher: item %r has unknown kind %r, treating as other", name, kind)
            kind = "other"
        url = raw.get("url") if isinstance(raw.get("url"), str) else ""
        notes = raw.get("notes") if isinstance(raw.get("notes"), str) else ""
        return cls(name=name.strip(), kind=kind, due=due, url=url, notes=notes)


def load_items(raw_list: object) -> list[WatchedItem]:
    """Parse a config item list, skipping bad entries instead of crashing."""
    if not isinstance(raw_list, list):
        return []
    items = []
    for raw in raw_list:
        item = WatchedItem.from_dict(raw)
        if item is not None:
            items.append(item)
    return items
