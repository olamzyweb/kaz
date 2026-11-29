"""Tests for timer, alarm, and once-per-session music interruption announcements."""
import pytest
import asyncio
from app.tools.timer_alarm import SetTimerArgs, SetAlarmArgs, set_timer_tool, set_alarm_tool, parse_timer_seconds, parse_alarm_time, list_active_timers
from app.audio.ducking import should_announce_music_interrupt

def test_parse_timer_seconds():
    assert parse_timer_seconds("set a timer for 5 minutes") == 300
    assert parse_timer_seconds("10 seconds") == 10
    assert parse_timer_seconds("1 hour 30 mins") == 5400

def test_parse_alarm_time():
    res = parse_alarm_time("set alarm for 7:30 am")
    assert res is not None
    dt, time_str = res
    assert "7:30 AM" in time_str.upper()

@pytest.mark.asyncio
async def test_set_timer_and_alarm():
    ok_t, msg_t = await set_timer_tool(SetTimerArgs(duration_str="2 seconds"))
    assert ok_t is True
    assert "Timer set" in msg_t

    ok_a, msg_a = await set_alarm_tool(SetAlarmArgs(time_str="11:59 PM"))
    assert ok_a is True
    assert "Alarm set" in msg_a

    timers_list = list_active_timers()
    assert "Timer" in timers_list or "Alarm" in timers_list
    await asyncio.sleep(2.5)
