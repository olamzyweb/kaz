"""Calendar & Reminders Tools — interactive natural calendar flow for TMB."""
from __future__ import annotations
import os
import re
from pydantic import BaseModel, Field
from app.memory.calendar import CalendarStore, sync_ics_feed

class AddCalendarEventArgs(BaseModel):
    title: str = Field(description="Title of the meeting or event")
    start_time: str = Field(default="Today", description="Start time or date e.g. Today at 3 PM, 2026-09-26 15:00")
    description: str = Field(default="", description="Optional details or description")
    location: str = Field(default="", description="Location or link e.g. Zoom, Google Meet, Office")

class GetCalendarArgs(BaseModel):
    query: str = Field(default="today", description="Query scope: 'today', 'upcoming', or 'all'")

class ClearCalendarArgs(BaseModel):
    scope: str = Field(default="today", description="Scope to clear: 'today' or 'all'")

class SyncCalendarFeedArgs(BaseModel):
    url: str = Field(default="", description="ICS or CalDAV feed URL (defaults to CALENDAR_ICS_URL env var)")

# Global interactive calendar flow state tracker
_calendar_flow = {
    "step": 0,  # 0: idle, 1: asked_add_if_empty, 2: asked_reminder_time
    "pending_title": "",
    "pending_id": None
}

def get_calendar_flow() -> dict:
    return _calendar_flow

def reset_calendar_flow():
    _calendar_flow["step"] = 0
    _calendar_flow["pending_title"] = ""
    _calendar_flow["pending_id"] = None

async def add_calendar_event(args: AddCalendarEventArgs):
    store = CalendarStore()
    event_id = store.add_event(args.title, args.start_time, args.description, args.location)
    _calendar_flow["step"] = 2
    _calendar_flow["pending_title"] = args.title
    _calendar_flow["pending_id"] = event_id
    return True, f"Okay, I've currently added {args.title} to your calendar. Would you like me to set up a reminder for it?"

async def get_calendar_events(args: GetCalendarArgs):
    store = CalendarStore()
    if "today" in args.query.lower():
        events = store.get_today_events()
    else:
        events = store.get_all_upcoming()

    if not events:
        _calendar_flow["step"] = 1
        return True, "You don't have any events on your calendar right now, TMB. Would you like me to add something to it?"

    summary_lines = []
    for e in events:
        loc = f" at {e['location']}" if e.get('location') else ""
        time_str = f" at {e['start_time']}" if e.get('start_time') and e['start_time'] != "Pending time" else ""
        summary_lines.append(f"{e['title']}{time_str}{loc}")

    if len(summary_lines) == 1:
        sched = summary_lines[0]
        return True, f"You have one event on your calendar, TMB: {sched}. Is there anything else you would like to add?"

    sched = ", ".join(summary_lines)
    return True, f"You have {len(events)} events scheduled on your calendar, TMB: {sched}. Would you like me to add anything else to your calendar?"

async def clear_calendar_events(args: ClearCalendarArgs):
    store = CalendarStore()
    reset_calendar_flow()
    if "today" in args.scope.lower():
        count = store.clear_today_events()
        return True, f"I've cleared your calendar for today, TMB. Removed {count} scheduled event{'s' if count != 1 else ''}."
    else:
        count = store.clear_all_events()
        return True, f"I've cleared all events from your calendar, TMB. Removed {count} events."

async def sync_calendar_feed(args: SyncCalendarFeedArgs):
    feed_url = (args.url or "").strip() or os.environ.get("CALENDAR_ICS_URL", "").strip()
    if not feed_url:
        return (
            False,
            "Calendar sync is not configured. Provide a feed url or set CALENDAR_ICS_URL.",
        )
    try:
        inserted, updated, total = await sync_ics_feed(feed_url)
        return (
            True,
            f"Synced {total} calendar event{'s' if total != 1 else ''} ({inserted} added, {updated} updated).",
        )
    except Exception as exc:
        return False, f"Failed to sync calendar feed: {exc}"
