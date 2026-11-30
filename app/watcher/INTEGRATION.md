# Watcher integration notes (for the integration agent)

The watcher itself is complete and tested on its own. This file says what
still needs wiring. Do not change the watcher API to fit the wiring; wire
the callers to the API below.

## What exists

- `app/watcher/items.py`: `WatchedItem` (name, kind, due date, optional url
  and notes), `KINDS` (domain, subscription, grant, hackathon, exam, other),
  `DEFAULT_WARNING_WINDOWS = [30, 14, 7, 1]`, `EXAMPLE_ITEMS` (examples
  only, never loaded), `load_items()` (skips bad entries, never raises).
- `app/watcher/checker.py`: `Watcher`, `DailyCheck`, plus module shortcuts
  `get_upcoming_deadlines(days, today=None)` and `get_overdue(today=None)`.
- `app/watcher/lookups.py`: optional RDAP domain expiry lookup
  (`check_domain_expiry`, `refresh_domain_item`) and a generic
  `fetch_url_text`. Standard library only, short timeout, returns None on
  any failure. Never required for the daily check.
- `tests/test_watcher.py`: 17 tests, fixed reference date 2026-11-30.

## Config block

Defaults live in `config/config.yaml` (add this block there; do not edit it
in this feature, it is a shared file owned by the integration step):

```yaml
watcher:
  enabled: true
  warning_windows: [30, 14, 7, 1]  # days ahead to warn; urgency escalates 30, 14, 7, 1
  items: []  # user fills in real items; see user overrides below
```

User overrides go in `~/.config/kaz-ai/config.yaml` (deep merged over the
defaults by `app/core/config.py`). That is where TMB puts his real items.
Example user entries (format only, not real data):

```yaml
watcher:
  items:
    - {name: "example.com", kind: "domain", due: "2027-01-15"}
    - {name: "Example grant application", kind: "grant", due: "2027-03-01",
       url: "https://example.com/grants"}
```

Rules: `name` (non-empty string) and `due` (YYYY-MM-DD) are required.
`kind` must be one of domain, subscription, grant, hackathon, exam, other;
anything else is treated as other with a log warning. `url` and `notes`
are optional strings. Bad entries are logged and skipped, never fatal.

## How the morning briefing should call it

In `app/tools/daily.py`, inside `daily_briefing()`, after the tasks block,
guarded so a watcher failure can never break the briefing (same try/except
pattern as the weather, calendar and tasks blocks):

```python
try:
    from app.watcher import Watcher
    watcher = Watcher.from_config()
    if watcher.items:
        check = watcher.check_daily()
        summary = watcher.format_summary(check)
        if summary:
            parts.append(summary)
except Exception:
    pass
```

Or, for only the near-term items, call the shortcuts directly:

```python
from app.watcher import get_overdue, get_upcoming_deadlines
overdue = get_overdue()
soon = get_upcoming_deadlines(7)
```

Do not import the watcher at module top level in `daily.py`; import inside
the function like the other optional blocks, so a watcher import problem
cannot break unrelated tools.

## Daily alert wiring (not yet done)

The watcher has `Watcher.check_and_alert(today=None)` which runs the daily
check and sends at most two HUD notifications via
`app.desktop.notifications.notify` (one overdue summary at critical
urgency, one upcoming summary, critical if anything is due within a day).
Nobody calls it on a schedule yet. The integration step should:

1. Add a daily scheduler entry for it, next to
   `schedule_daily_briefing_push()` in `app/tools/daily.py` and its
   `asyncio.create_task` call in `app/main.py`, reusing the same
   once-a-day pattern and the `briefing.time` slot or a `watcher.time`
   config key if a separate time is wanted.
2. Respect `watcher.enabled` (default true): skip the run when false.
3. Keep the call inside try/except with logging, as the briefing push does.

The phone push path (`app/remote/push.py`) is intentionally not wired in:
the HUD notification is the alert channel for now. If a phone push is
wanted later, mirror `_push_daily_briefing()` with the watcher summary.

## New dependencies

None. The watcher uses only the standard library plus the existing
`app.core.config` and `app.desktop.notifications` modules. The optional
RDAP lookup uses `urllib` only, no new package.

## What is unverified

- Live RDAP lookup against a real domain: only the failure paths are
  tested (offline raises URLError, bad payload returns None). A live
  lookup was not run here, so `check_domain_expiry` against a real
  domain and `refresh_domain_item` end to end are unverified.
- The morning briefing integration and the daily scheduler wiring do not
  exist yet; they are described above for the integration agent.
- No real user items exist yet; the shipped default list is empty and the
  only entries in the repo are clearly marked examples.
