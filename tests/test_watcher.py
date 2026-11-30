"""Tests for the deadline and renewal watcher. Fixed reference date throughout."""
import datetime
import urllib.error

from app.watcher import (
    EXAMPLE_ITEMS,
    KINDS,
    WatchedItem,
    Watcher,
    load_items,
)
from app.watcher.lookups import check_domain_expiry, refresh_domain_item

REF = datetime.date(2026, 11, 30)


def _item(name, days_from_ref, kind="other"):
    return WatchedItem(name=name, kind=kind, due=REF + datetime.timedelta(days=days_from_ref))


def _watcher():
    return Watcher(items=[
        _item("overdue by 10", -10, "grant"),
        _item("overdue by 1", -1, "domain"),
        _item("due today", 0, "exam"),
        _item("due in 1", 1, "subscription"),
        _item("due in 7", 7, "hackathon"),
        _item("due in 14", 14, "grant"),
        _item("due in 30", 30, "domain"),
        _item("due in 31", 31, "other"),
        _item("due in 90", 90, "other"),
    ])


def test_warning_window_30_days():
    found = _watcher().get_upcoming_deadlines(30, REF)
    names = [i.name for i in found]
    assert names == ["due today", "due in 1", "due in 7", "due in 14", "due in 30"]
    assert "due in 31" not in names and "due in 90" not in names


def test_warning_window_14_days():
    names = [i.name for i in _watcher().get_upcoming_deadlines(14, REF)]
    assert names == ["due today", "due in 1", "due in 7", "due in 14"]


def test_warning_window_7_days():
    names = [i.name for i in _watcher().get_upcoming_deadlines(7, REF)]
    assert names == ["due today", "due in 1", "due in 7"]


def test_warning_window_1_day():
    names = [i.name for i in _watcher().get_upcoming_deadlines(1, REF)]
    assert names == ["due today", "due in 1"]


def test_overdue_detection():
    overdue = _watcher().get_overdue(REF)
    assert [i.name for i in overdue] == ["overdue by 10", "overdue by 1"]
    assert all(i.days_until(REF) < 0 for i in overdue)


def test_far_future_not_flagged():
    check = _watcher().check_daily(REF)
    names = [i.name for i in check.upcoming]
    assert "due in 31" not in names and "due in 90" not in names
    assert check.by_window[1] == [i for i in check.upcoming if i.days_until(REF) <= 1]
    assert len(check.by_window[30]) == 5
    assert len(check.by_window[14]) == 4


def test_urgency_escalates_as_date_approaches():
    item = _item("grant deadline", 30, "grant")
    assert item.urgency(REF) == "upcoming"
    assert item.urgency(REF + datetime.timedelta(days=16)) == "soon"
    assert item.urgency(REF + datetime.timedelta(days=23)) == "urgent"
    assert item.urgency(REF + datetime.timedelta(days=29)) == "critical"
    assert item.urgency(REF + datetime.timedelta(days=31)) == "overdue"
    assert _item("far away", 90).urgency(REF) is None


def test_empty_list_flags_nothing():
    watcher = Watcher(items=[])
    check = watcher.check_daily(REF)
    assert check.overdue == [] and check.upcoming == [] and not check.has_anything
    assert watcher.format_summary(check) == ""
    assert watcher.alert(check, notifier=lambda *a, **k: True) == 0


def test_all_kinds_accepted_and_unknown_kind_becomes_other():
    for kind in KINDS:
        item = WatchedItem.from_dict({"name": "x", "kind": kind, "due": "2026-12-15"})
        assert item is not None and item.kind == kind
    item = WatchedItem.from_dict({"name": "x", "kind": "birthday", "due": "2026-12-15"})
    assert item is not None and item.kind == "other"


def test_bad_entries_skipped_not_fatal():
    items = load_items([
        {"name": "good", "kind": "grant", "due": "2026-12-15"},
        {"name": "", "kind": "grant", "due": "2026-12-15"},
        {"name": "no date", "kind": "grant"},
        {"name": "bad date", "kind": "grant", "due": "next Friday"},
        "not a dict",
        {"name": "bad kind", "kind": "mystery", "due": "2026-12-15"},
    ])
    assert [i.name for i in items] == ["good", "bad kind"]
    assert load_items("not a list") == []
    assert load_items(None) == []


def test_example_items_are_examples_only_and_parse():
    assert EXAMPLE_ITEMS, "example entries must exist to document the format"
    items = load_items(EXAMPLE_ITEMS)
    assert len(items) == len(EXAMPLE_ITEMS)
    assert all(i.kind in KINDS for i in items)
    assert Watcher(items=[]).get_overdue(REF) == []


def test_format_summary_and_labels():
    check = _watcher().check_daily(REF)
    summary = _watcher().format_summary(check)
    assert summary.startswith("Overdue: ")
    assert "overdue by 10 days" in summary
    assert "due today" in summary and "due in 30 days" in summary
    assert _item("today", 0).label(REF).endswith("due today, 2026-11-30")
    assert _item("tomorrow", 1).label(REF).endswith("due tomorrow, 2026-12-01")


def test_alert_sends_at_most_two_notifications():
    sent = []

    def fake_notifier(title, body, urgency="normal"):
        sent.append((title, urgency))
        return True

    assert _watcher().alert(_watcher().check_daily(REF), notifier=fake_notifier) == 2
    assert sent[0] == ("Overdue deadlines", "critical")
    assert sent[1] == ("Deadlines coming up", "critical")


def test_alert_quiet_when_only_far_future_items():
    sent = []
    watcher = Watcher(items=[_item("far", 90)])
    assert watcher.alert(watcher.check_daily(REF),
                         notifier=lambda *a, **k: sent.append(a)) == 0
    assert sent == []


def test_custom_windows_respected():
    watcher = Watcher(items=[_item("in 10", 10)], warning_windows=[10, 3])
    assert watcher.max_window == 10
    assert len(watcher.check_daily(REF).upcoming) == 1
    assert watcher.check_daily(REF).by_window == {
        3: [], 10: watcher.get_upcoming_deadlines(10, REF)}


def test_live_lookup_fails_gracefully_offline(monkeypatch):
    def boom(*args, **kwargs):
        raise urllib.error.URLError("no network")

    monkeypatch.setattr("app.watcher.lookups.urllib.request.urlopen", boom)
    assert check_domain_expiry("example.com") is None
    item = WatchedItem(name="example.com", kind="domain", due=REF)
    assert refresh_domain_item(item) is None
    assert refresh_domain_item(_item("not a domain", 5, "grant")) is None
    assert check_domain_expiry("not a domain") is None
    assert check_domain_expiry("") is None


def test_live_lookup_bad_payload_returns_none(monkeypatch):
    class FakeResponse:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def read(self):
            return b"not json"

    monkeypatch.setattr("app.watcher.lookups.urllib.request.urlopen",
                        lambda *a, **k: FakeResponse())
    assert check_domain_expiry("example.com") is None
