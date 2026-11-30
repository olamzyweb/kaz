"""Deadline and renewal watcher for KAZ AI.

Config-driven list of deadlines and renewals (domains, subscriptions,
grants, hackathons, exams). Daily check flags what is due soon or already
overdue, and alerts through the HUD notification path.
"""
from app.watcher.checker import DailyCheck, Watcher, get_overdue, get_upcoming_deadlines
from app.watcher.items import (
    DEFAULT_WARNING_WINDOWS,
    EXAMPLE_ITEMS,
    KINDS,
    WatchedItem,
    load_items,
    parse_date,
)
from app.watcher.lookups import check_domain_expiry, fetch_url_text, refresh_domain_item

__all__ = [
    "DailyCheck",
    "Watcher",
    "WatchedItem",
    "KINDS",
    "DEFAULT_WARNING_WINDOWS",
    "EXAMPLE_ITEMS",
    "load_items",
    "parse_date",
    "get_overdue",
    "get_upcoming_deadlines",
    "check_domain_expiry",
    "fetch_url_text",
    "refresh_domain_item",
]
