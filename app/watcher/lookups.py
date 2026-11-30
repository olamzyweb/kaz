"""Optional live lookups: refresh a due date from a public source.

These are strictly optional. The config list is the source of truth, and
every function here returns None instead of raising when offline, when the
source has no answer, or when the response is unusable. Nothing in the
watcher blocks on these; callers must treat None as "keep the config date".

No new dependencies: standard library only. No API keys, no auth.
"""
from __future__ import annotations

import datetime
import json
import logging
import urllib.error
import urllib.request

from app.watcher.items import WatchedItem

log = logging.getLogger("kaz-ai.watcher")

RDAP_URL = "https://rdap.org/domain/{domain}"


def fetch_url_text(url: str, timeout: float = 5.0) -> str | None:
    """Fetch a URL as text. Returns None on any failure (offline, timeout, HTTP error)."""
    try:
        request = urllib.request.Request(url, headers={"User-Agent": "KAZ-AI watcher"})
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return response.read().decode("utf-8", errors="replace")
    except Exception as exc:
        log.debug("Watcher lookup failed for %s: %s", url, exc)
        return None


def check_domain_expiry(domain: str, timeout: float = 5.0) -> datetime.date | None:
    """Look up a domain expiry date via RDAP. Returns None when it cannot tell.

    Never raises and never blocks long: a short timeout, one request.
    """
    domain = (domain or "").strip().lower()
    if not domain or " " in domain or "." not in domain:
        return None
    text = fetch_url_text(RDAP_URL.format(domain=domain), timeout=timeout)
    if not text:
        return None
    try:
        data = json.loads(text)
    except ValueError:
        return None
    for event in data.get("events", []) or []:
        if event.get("eventAction") == "expiration":
            try:
                return datetime.date.fromisoformat(event["eventDate"][:10])
            except (KeyError, TypeError, ValueError):
                return None
    return None


def refresh_domain_item(item: WatchedItem, timeout: float = 5.0) -> WatchedItem | None:
    """Return a copy of a domain item with a refreshed due date, or None.

    Uses the item name as the domain (it must look like one). None means
    the lookup failed or found no expiry, so keep the config date.
    """
    if item.kind != "domain":
        return None
    expiry = check_domain_expiry(item.name, timeout=timeout)
    if expiry is None:
        return None
    if expiry == item.due:
        return item
    return WatchedItem(name=item.name, kind=item.kind, due=expiry,
                       url=item.url, notes=item.notes)
