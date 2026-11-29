import pytest

@pytest.fixture(autouse=True)
def _isolate_timers_db(tmp_path, monkeypatch):
    """Timers persist to SQLite now; tests must never write to the real ~/.local/share/kaz-ai database."""
    from app.tools import timer_alarm
    monkeypatch.setattr(timer_alarm, "_DB_OVERRIDE", tmp_path / "timers-test.db")
