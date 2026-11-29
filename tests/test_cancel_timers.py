import time
import pytest
from app.tools import timer_alarm as ta

@pytest.fixture(autouse=True)
def isolated(tmp_path, monkeypatch):
    monkeypatch.setattr(ta, "_DB_OVERRIDE", tmp_path / "t.db")
    monkeypatch.setattr("app.ui.bridge.send", lambda e: False)  # no HUD in tests
    async def _no_sound(name):
        return None
    monkeypatch.setattr("app.audio.sounds.play_sound", _no_sound)
    ta._active_timers.clear()
    yield
    for t in list(ta._active_timers.values()):
        t.task.cancel()
    ta._active_timers.clear()

def _rows():
    conn = ta._db()
    try:
        return [dict(r) for r in conn.execute("SELECT * FROM timers ORDER BY id")]
    finally:
        conn.close()

@pytest.mark.asyncio
async def test_cancel_scopes_and_db_status():
    await ta.set_timer_tool(ta.SetTimerArgs(duration_str="10 minutes"))
    await ta.set_alarm_tool(ta.SetAlarmArgs(time_str="11:30 PM"))
    await ta.set_alarm_tool(ta.SetAlarmArgs(time_str="6:00 AM"))
    assert len(ta._active_timers) == 3 and len(_rows()) == 3

    ok, msg = await ta.cancel_timers(ta.CancelTimersArgs(scope="alarms"))
    assert ok and "2 alarms" in msg and len(ta._active_timers) == 1
    assert sorted(r["status"] for r in _rows()) == ["active", "cancelled", "cancelled"]

    ok, msg = await ta.cancel_timers(ta.CancelTimersArgs(scope="all"))
    assert "1 timer" in msg and not ta._active_timers
    assert all(r["status"] == "cancelled" for r in _rows())
    assert "no active" in (await ta.cancel_timers(ta.CancelTimersArgs(scope="all")))[1]

@pytest.mark.asyncio
async def test_alarm_survives_restart():
    await ta.set_alarm_tool(ta.SetAlarmArgs(time_str="11:59 PM"))
    for t in list(ta._active_timers.values()):   # simulate the daemon dying: tasks vanish, DB stays
        t.task.cancel()
    ta._active_timers.clear()
    assert await ta.restore_timers() == 1
    (t,) = ta._active_timers.values()
    assert t.is_alarm and "11:59 PM" in t.label

@pytest.mark.asyncio
async def test_long_overdue_is_missed_not_rung():
    conn = ta._db()
    conn.execute("INSERT INTO timers (kind, label, target_ts, duration_s) VALUES ('alarm', 'alarm for 7:00 AM', ?, 60)", (time.time() - 3 * 3600,))
    conn.commit(); conn.close()
    assert await ta.restore_timers() == 0
    assert _rows()[0]["status"] == "missed"

@pytest.mark.asyncio
async def test_recently_overdue_still_rings():
    conn = ta._db()
    conn.execute("INSERT INTO timers (kind, label, target_ts, duration_s) VALUES ('timer', '5 minutes', ?, 300)", (time.time() - 30,))
    conn.commit(); conn.close()
    assert await ta.restore_timers() == 1
