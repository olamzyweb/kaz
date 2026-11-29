import asyncio
import datetime
from unittest import mock
from app.memory import calendar as cal

def test_parses_today_and_tomorrow_and_iso():
    now = datetime.datetime.now()
    at3 = cal.parse_event_datetime("Today at 3 PM")
    assert at3.date() == now.date() and at3.hour == 15
    tmrw = cal.parse_event_datetime("tomorrow at 9am")
    assert tmrw.date() == (now.date() + datetime.timedelta(days=1)) and tmrw.hour == 9
    iso = cal.parse_event_datetime("2026-09-26 15:00")
    assert iso.year == 2026 and iso.month == 9 and iso.day == 26 and iso.hour == 15

def test_bare_relative_word_with_no_time_is_unparseable():
    assert cal.parse_event_datetime("Today") is None

def test_garbage_is_unparseable():
    assert cal.parse_event_datetime("whenever works I guess") is None

def _event(id=1, title="Standup", start_time="", location="", reminder_minutes=15):
    return {"id": id, "title": title, "start_time": start_time, "location": location, "reminder_minutes": reminder_minutes}

def test_fires_when_inside_the_reminder_window():
    now = datetime.datetime.now()
    soon = now + datetime.timedelta(minutes=10)
    event = _event(start_time=soon.strftime("%Y-%m-%d %H:%M"), reminder_minutes=15)
    store = mock.Mock()
    store.get_unreminded.return_value = [event]
    fired = []
    async def fake_fire(e): fired.append(e["id"])
    with mock.patch.object(cal, "CalendarStore", return_value=store), \
         mock.patch.object(cal, "_fire_reminder", fake_fire), \
         mock.patch("asyncio.sleep", side_effect=[None, asyncio.CancelledError]):
        try:
            asyncio.run(cal.watch_calendar_reminders(poll_seconds=0))
        except asyncio.CancelledError:
            pass
    assert fired == [1]
    store.mark_reminded.assert_called_once_with(1)

def test_does_not_fire_before_the_reminder_window():
    now = datetime.datetime.now()
    later = now + datetime.timedelta(hours=3)
    event = _event(start_time=later.strftime("%Y-%m-%d %H:%M"), reminder_minutes=15)
    store = mock.Mock()
    store.get_unreminded.return_value = [event]
    fired = []
    async def fake_fire(e): fired.append(e["id"])
    with mock.patch.object(cal, "CalendarStore", return_value=store), \
         mock.patch.object(cal, "_fire_reminder", fake_fire), \
         mock.patch("asyncio.sleep", side_effect=[None, asyncio.CancelledError]):
        try:
            asyncio.run(cal.watch_calendar_reminders(poll_seconds=0))
        except asyncio.CancelledError:
            pass
    assert fired == []
    store.mark_reminded.assert_not_called()

def test_stale_event_marked_reminded_but_not_announced():
    """The daemon was off through it: stop tracking it, but don't suddenly announce a 5-hour-old meeting."""
    now = datetime.datetime.now()
    long_ago = now - datetime.timedelta(hours=5)
    event = _event(start_time=long_ago.strftime("%Y-%m-%d %H:%M"), reminder_minutes=15)
    store = mock.Mock()
    store.get_unreminded.return_value = [event]
    fired = []
    async def fake_fire(e): fired.append(e["id"])
    with mock.patch.object(cal, "CalendarStore", return_value=store), \
         mock.patch.object(cal, "_fire_reminder", fake_fire), \
         mock.patch("asyncio.sleep", side_effect=[None, asyncio.CancelledError]):
        try:
            asyncio.run(cal.watch_calendar_reminders(poll_seconds=0))
        except asyncio.CancelledError:
            pass
    assert fired == []
    store.mark_reminded.assert_called_once_with(1)
