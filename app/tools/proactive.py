"""Proactive PA loops: 10-minute pre-meeting briefing and end-of-day wrap-up."""
from __future__ import annotations

import asyncio
import datetime
import logging
from pydantic import BaseModel, Field

from app.memory.calendar import CalendarStore, parse_event_datetime
from app.memory.tasks import TaskStore

log = logging.getLogger("kaz-ai.proactive")

_briefed_event_ids: set[int] = set()
_last_eod_date: datetime.date | None = None


class ProactiveBriefArgs(BaseModel):
    include_tomorrow: bool = Field(default=True, description="Include tomorrow's first calendar event")


def build_pre_meeting_brief(event: dict, now: datetime.datetime | None = None) -> str:
    """Build a concise spoken/notification brief for an upcoming calendar event."""
    now = now or datetime.datetime.now()
    title = (event.get("title") or "Untitled meeting").strip()
    start_raw = (event.get("start_time") or "").strip()
    when = parse_event_datetime(start_raw) if start_raw else None

    if when is not None:
        mins = max(0, round((when - now).total_seconds() / 60.0))
        time_str = when.strftime("%H:%M")
        when_phrase = "starting now" if mins == 0 else f"in {mins} minute{'s' if mins != 1 else ''} at {time_str}"
    elif start_raw:
        when_phrase = f"at {start_raw}"
    else:
        when_phrase = "coming up soon"

    parts = [f"Heads up: {title} is {when_phrase}"]
    location = (event.get("location") or "").strip()
    if location:
        parts[0] += f", location: {location}"
    parts[0] += "."

    description = (event.get("description") or "").strip()
    if description:
        parts.append(f"Notes: {description}.")
    return " ".join(parts)


def check_upcoming_meetings(
    within_minutes: int = 10,
    now: datetime.datetime | None = None,
    briefed_ids: set[int] | None = None,
) -> list[dict]:
    """Return briefs for unbriefed events starting within `within_minutes`."""
    now = now or datetime.datetime.now()
    seen = briefed_ids if briefed_ids is not None else _briefed_event_ids
    results: list[dict] = []

    for event in CalendarStore().get_all_upcoming(limit=50):
        ev_id = event.get("id")
        if ev_id is not None and ev_id in seen:
            continue
        when = parse_event_datetime(event.get("start_time", ""))
        if when is None:
            continue
        delta_min = (when - now).total_seconds() / 60.0
        if 0 <= delta_min <= within_minutes:
            if ev_id is not None:
                seen.add(ev_id)
            results.append({"event": event, "brief": build_pre_meeting_brief(event, now=now)})

    return results


def _tomorrow_first_event(now: datetime.datetime) -> dict | None:
    tomorrow = now.date() + datetime.timedelta(days=1)
    candidates: list[tuple[datetime.datetime, dict]] = []
    for event in CalendarStore().get_all_upcoming(limit=50):
        when = parse_event_datetime(event.get("start_time", ""))
        if when is not None and when.date() == tomorrow:
            candidates.append((when, event))
    if not candidates:
        return None
    candidates.sort(key=lambda item: item[0])
    return candidates[0][1]


def build_eod_wrapup(
    now: datetime.datetime | None = None,
    include_tomorrow: bool = True,
) -> str:
    """Summarize completed tasks, open tasks, and tomorrow's first calendar event."""
    now = now or datetime.datetime.now()
    tasks = TaskStore().list(limit=100)
    completed = [t for t in tasks if t.get("completed")]
    open_tasks = [t for t in tasks if not t.get("completed")]

    parts = ["End of day wrap-up."]
    if completed:
        titles = ", ".join(t["title"] for t in completed[:5])
        suffix = f" and {len(completed) - 5} more" if len(completed) > 5 else ""
        parts.append(f"Completed {len(completed)} task{'s' if len(completed) != 1 else ''}: {titles}{suffix}.")
    else:
        parts.append("No tasks completed.")

    if open_tasks:
        titles = ", ".join(t["title"] for t in open_tasks[:5])
        suffix = f" and {len(open_tasks) - 5} more" if len(open_tasks) > 5 else ""
        parts.append(f"You have {len(open_tasks)} open task{'s' if len(open_tasks) != 1 else ''}: {titles}{suffix}.")
    else:
        parts.append("All tasks are clear.")

    if include_tomorrow:
        first = _tomorrow_first_event(now)
        if first:
            when = parse_event_datetime(first.get("start_time", ""))
            time_label = when.strftime("%H:%M") if when else first.get("start_time", "")
            parts.append(f"Tomorrow's first event: {first['title']} at {time_label}.")
        else:
            parts.append("Your calendar is clear tomorrow.")

    return " ".join(parts)


async def eod_wrapup_tool(args: ProactiveBriefArgs) -> tuple[bool, str]:
    """On-demand tool for end-of-day wrap-up."""
    try:
        return True, build_eod_wrapup(include_tomorrow=args.include_tomorrow)
    except Exception as e:
        return False, f"Could not build end-of-day wrap-up: {e}"


def _parse_hhmm(hhmm: str) -> tuple[int, int]:
    try:
        hour, minute = (int(x) for x in str(hhmm).strip().split(":", 1))
        if 0 <= hour <= 23 and 0 <= minute <= 59:
            return hour, minute
    except Exception:
        pass
    return 18, 0


async def _deliver_proactive(
    title: str,
    message: str,
    tag: str,
    tts=None,
    overlay=None,
    is_quiet=None,
) -> bool:
    if is_quiet and is_quiet():
        return False
    try:
        from app.remote.push import notify
        await notify(title, message, tag=tag)
    except Exception:
        log.debug("Proactive push failed", exc_info=True)
    if overlay:
        try:
            overlay.update(title, message)
        except Exception:
            log.debug("Proactive overlay update failed", exc_info=True)
    if tts:
        try:
            await tts.speak(message)
        except Exception:
            log.debug("Proactive TTS failed", exc_info=True)
    return True


async def run_proactive_tick(
    tts=None,
    overlay=None,
    is_quiet=None,
    now: datetime.datetime | None = None,
    eod_time: str | None = None,
) -> None:
    """Single check pass for upcoming meetings and EOD wrap-up."""
    global _last_eod_date
    if is_quiet and is_quiet():
        return

    now = now or datetime.datetime.now()
    for item in check_upcoming_meetings(within_minutes=10, now=now):
        ev = item["event"]
        tag = f"kaz-premeeting-{ev.get('id', 'x')}"
        await _deliver_proactive("Upcoming Meeting", item["brief"], tag, tts=tts, overlay=overlay, is_quiet=is_quiet)

    if eod_time is None:
        from app.core.config import get_config
        eod_time = get_config().get("proactive.eod_time", "18:00")
    hour, minute = _parse_hhmm(eod_time)
    target = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
    elapsed = (now - target).total_seconds()
    if _last_eod_date != now.date() and 0 <= elapsed <= 3600:
        _last_eod_date = now.date()
        summary = build_eod_wrapup(now=now)
        await _deliver_proactive("End of Day Wrap-up", summary, "kaz-eod-wrapup", tts=tts, overlay=overlay, is_quiet=is_quiet)


async def watch_proactive_pa(
    tts=None,
    overlay=None,
    is_quiet=None,
    poll_seconds: float = 60.0,
) -> None:
    """Background loop for pre-meeting briefings and end-of-day wrap-up."""
    while True:
        try:
            await run_proactive_tick(tts=tts, overlay=overlay, is_quiet=is_quiet)
        except asyncio.CancelledError:
            raise
        except Exception:
            log.exception("Proactive PA tick failed")
        await asyncio.sleep(poll_seconds)
