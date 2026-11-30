"""Daily deadline check: what is due soon, what is already overdue.

The watcher is independent of the morning briefing and the HUD. It reads
a plain list of WatchedItem objects, works out which ones fall inside the
warning windows, and returns plain data. The briefing (next phase) calls
get_upcoming_deadlines() / get_overdue() and formats the result; alert()
sends the same result through the existing HUD notification path.
"""
from __future__ import annotations

import datetime
import logging
from dataclasses import dataclass, field

from app.watcher.items import DEFAULT_WARNING_WINDOWS, WatchedItem, load_items

log = logging.getLogger("kaz-ai.watcher")


@dataclass
class DailyCheck:
    today: datetime.date
    overdue: list[WatchedItem] = field(default_factory=list)
    upcoming: list[WatchedItem] = field(default_factory=list)
    by_window: dict[int, list[WatchedItem]] = field(default_factory=dict)

    @property
    def has_anything(self) -> bool:
        return bool(self.overdue or self.upcoming)


class Watcher:
    """Config-driven deadline watcher. No network, no side effects in checks."""

    def __init__(self, items: list[WatchedItem] | None = None,
                 warning_windows: list[int] | None = None):
        self.items = list(items or [])
        windows = list(warning_windows) if warning_windows else list(DEFAULT_WARNING_WINDOWS)
        self.warning_windows = sorted({w for w in windows if isinstance(w, int) and w >= 0})
        if not self.warning_windows:
            self.warning_windows = list(DEFAULT_WARNING_WINDOWS)

    @classmethod
    def from_config(cls, config=None) -> "Watcher":
        """Build from the KAZ config: watcher.items, watcher.warning_windows.

        Ships with an empty item list; the user adds real items in
        ~/.config/kaz-ai/config.yaml. Bad entries are skipped, never fatal.
        """
        if config is None:
            from app.core.config import get_config
            config = get_config()
        raw_windows = config.get("watcher.warning_windows", DEFAULT_WARNING_WINDOWS)
        if not isinstance(raw_windows, list):
            raw_windows = DEFAULT_WARNING_WINDOWS
        return cls(items=load_items(config.get("watcher.items", [])),
                   warning_windows=raw_windows)

    @property
    def max_window(self) -> int:
        return max(self.warning_windows)

    def get_overdue(self, today: datetime.date | None = None) -> list[WatchedItem]:
        today = today or datetime.date.today()
        overdue = [i for i in self.items if i.days_until(today) < 0]
        return sorted(overdue, key=lambda i: (i.due, i.name))

    def get_upcoming_deadlines(self, days: int,
                               today: datetime.date | None = None) -> list[WatchedItem]:
        """Items due within `days` days, soonest first. Today counts as due."""
        today = today or datetime.date.today()
        upcoming = [i for i in self.items if 0 <= i.days_until(today) <= days]
        return sorted(upcoming, key=lambda i: (i.due, i.name))

    def check_daily(self, today: datetime.date | None = None) -> DailyCheck:
        """One daily pass: overdue plus everything inside the largest window."""
        today = today or datetime.date.today()
        check = DailyCheck(today=today)
        check.overdue = self.get_overdue(today)
        check.upcoming = self.get_upcoming_deadlines(self.max_window, today)
        check.by_window = {w: self.get_upcoming_deadlines(w, today)
                           for w in self.warning_windows}
        return check

    def format_lines(self, check: DailyCheck) -> list[str]:
        lines = [i.label(check.today) for i in check.overdue]
        lines += [i.label(check.today) for i in check.upcoming]
        return lines

    def format_summary(self, check: DailyCheck) -> str:
        """One short paragraph for the morning briefing. Empty when nothing is due."""
        if not check.has_anything:
            return ""
        parts = []
        if check.overdue:
            names = ", ".join(i.label(check.today) for i in check.overdue)
            parts.append(f"Overdue: {names}.")
        if check.upcoming:
            names = ", ".join(i.label(check.today) for i in check.upcoming)
            parts.append(f"Coming up: {names}.")
        return " ".join(parts)

    def alert(self, check: DailyCheck | None = None,
              today: datetime.date | None = None,
              notifier=None) -> int:
        """Send the check result through the HUD notification path.

        At most two notifications: one overdue summary (critical) and one
        upcoming summary (critical if anything is due within a day, else
        normal). Returns how many were sent. Pass a `notifier` callable
        (title, body, urgency) to override the HUD path, used by tests.
        """
        check = check or self.check_daily(today)
        if not check.has_anything:
            return 0
        if notifier is None:
            from app.desktop.notifications import notify

            def notifier(title: str, body: str, urgency: str = "normal") -> bool:
                return notify(title, body, urgency=urgency)
        sent = 0
        if check.overdue:
            body = "; ".join(i.label(check.today) for i in check.overdue)
            notifier("Overdue deadlines", body, urgency="critical")
            sent += 1
        if check.upcoming:
            body = "; ".join(i.label(check.today) for i in check.upcoming)
            urgent = any(i.days_until(check.today) <= 1 for i in check.upcoming)
            notifier("Deadlines coming up", body,
                     urgency="critical" if urgent else "normal")
            sent += 1
        return sent

    def check_and_alert(self, today: datetime.date | None = None,
                        notifier=None) -> DailyCheck:
        """Daily check plus HUD alert. Returns the check so callers can reuse it."""
        check = self.check_daily(today)
        self.alert(check, notifier=notifier)
        return check


def get_upcoming_deadlines(days: int, today: datetime.date | None = None) -> list[WatchedItem]:
    """Module-level shortcut for the briefing: config items due within `days`."""
    return Watcher.from_config().get_upcoming_deadlines(days, today)


def get_overdue(today: datetime.date | None = None) -> list[WatchedItem]:
    """Module-level shortcut for the briefing: config items already past due."""
    return Watcher.from_config().get_overdue(today)
