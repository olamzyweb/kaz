import datetime
from unittest.mock import AsyncMock, MagicMock, patch
import pytest

from app.tools import proactive


@pytest.fixture(autouse=True)
def _reset_proactive_state():
    proactive._briefed_event_ids.clear()
    proactive._last_eod_date = None
    yield
    proactive._briefed_event_ids.clear()
    proactive._last_eod_date = None


def test_build_pre_meeting_brief_with_details():
    now = datetime.datetime(2026, 11, 30, 14, 52)
    event = {
        "id": 1,
        "title": "Design Review",
        "start_time": "2026-11-30 15:00",
        "location": "Zoom",
        "description": "Finalize API schema",
    }
    brief = proactive.build_pre_meeting_brief(event, now=now)
    assert "Design Review" in brief
    assert "8 minutes" in brief
    assert "15:00" in brief
    assert "Zoom" in brief
    assert "Finalize API schema" in brief


def test_check_upcoming_meetings_tracks_briefed_ids():
    now = datetime.datetime(2026, 11, 30, 14, 52)
    events = [
        {"id": 10, "title": "Standup", "start_time": "2026-11-30 15:00", "location": "", "description": ""},
        {"id": 11, "title": "Later Sync", "start_time": "2026-11-30 15:30", "location": "", "description": ""},
        {"id": 12, "title": "Past Event", "start_time": "2026-11-30 14:40", "location": "", "description": ""},
    ]
    with patch.object(proactive.CalendarStore, "get_all_upcoming", return_value=events):
        first = proactive.check_upcoming_meetings(within_minutes=10, now=now)
        second = proactive.check_upcoming_meetings(within_minutes=10, now=now)

    assert len(first) == 1
    assert first[0]["event"]["id"] == 10
    assert "Standup" in first[0]["brief"]
    assert second == []


def test_build_eod_wrapup_summarizes_tasks_and_tomorrow():
    now = datetime.datetime(2026, 11, 30, 18, 0)
    tasks = [
        {"id": 1, "title": "Ship PR", "completed": 1},
        {"id": 2, "title": "Write tests", "completed": 1},
        {"id": 3, "title": "Review docs", "completed": 0},
    ]
    events = [
        {"id": 1, "title": "Afternoon Sync", "start_time": "2026-12-01 14:00"},
        {"id": 2, "title": "Morning Standup", "start_time": "2026-12-01 09:00"},
        {"id": 3, "title": "Today Lunch", "start_time": "2026-11-30 12:00"},
    ]
    with patch.object(proactive.TaskStore, "list", return_value=tasks), \
         patch.object(proactive.CalendarStore, "get_all_upcoming", return_value=events):
        summary = proactive.build_eod_wrapup(now=now)

    assert "Completed 2 tasks: Ship PR, Write tests." in summary
    assert "1 open task: Review docs." in summary
    assert "Tomorrow's first event: Morning Standup at 09:00." in summary


def test_build_eod_wrapup_empty_state():
    now = datetime.datetime(2026, 11, 30, 18, 0)
    with patch.object(proactive.TaskStore, "list", return_value=[]), \
         patch.object(proactive.CalendarStore, "get_all_upcoming", return_value=[]):
        summary = proactive.build_eod_wrapup(now=now)

    assert "No tasks completed." in summary
    assert "All tasks are clear." in summary
    assert "Your calendar is clear tomorrow." in summary


@pytest.mark.asyncio
async def test_eod_wrapup_tool_returns_summary():
    with patch.object(proactive, "build_eod_wrapup", return_value="End of day wrap-up. All tasks are clear."):
        ok, msg = await proactive.eod_wrapup_tool(proactive.ProactiveBriefArgs())
    assert ok is True
    assert "End of day wrap-up." in msg


@pytest.mark.asyncio
async def test_run_proactive_tick_respects_standby_is_quiet():
    now = datetime.datetime(2026, 11, 30, 18, 0)
    tts = MagicMock()
    tts.speak = AsyncMock()
    overlay = MagicMock()

    with patch("app.remote.push.notify", new=AsyncMock()) as mock_push, \
         patch.object(proactive.CalendarStore, "get_all_upcoming", return_value=[]), \
         patch.object(proactive.TaskStore, "list", return_value=[]):
        await proactive.run_proactive_tick(
            tts=tts,
            overlay=overlay,
            is_quiet=lambda: True,
            now=now,
            eod_time="18:00",
        )

    tts.speak.assert_not_called()
    overlay.update.assert_not_called()
    mock_push.assert_not_called()


@pytest.mark.asyncio
async def test_run_proactive_tick_delivers_eod_once_per_day():
    now = datetime.datetime(2026, 11, 30, 18, 5)
    tts = MagicMock()
    tts.speak = AsyncMock()
    overlay = MagicMock()

    with patch("app.remote.push.notify", new=AsyncMock()) as mock_push, \
         patch.object(proactive.CalendarStore, "get_all_upcoming", return_value=[]), \
         patch.object(proactive.TaskStore, "list", return_value=[]):
        await proactive.run_proactive_tick(
            tts=tts,
            overlay=overlay,
            is_quiet=lambda: False,
            now=now,
            eod_time="18:00",
        )
        await proactive.run_proactive_tick(
            tts=tts,
            overlay=overlay,
            is_quiet=lambda: False,
            now=now + datetime.timedelta(minutes=5),
            eod_time="18:00",
        )

    assert tts.speak.await_count == 1
    assert overlay.update.call_count == 1
    assert mock_push.await_count == 1
