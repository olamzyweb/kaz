import sqlite3
from email.message import EmailMessage
from unittest import mock

import httpx
import pytest

from app.memory import calendar as cal_mem
from app.tools import calendar as cal_tools
from app.tools import email as email_tools


def _raw_email(sender: str, subject: str, body: str, date: str = "Mon, 30 Nov 2026 09:00:00 +0000") -> bytes:
    msg = EmailMessage()
    msg["From"] = sender
    msg["To"] = "me@example.com"
    msg["Subject"] = subject
    msg["Date"] = date
    msg.set_content(body)
    return msg.as_bytes()


def _make_memory_db():
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    conn.execute("""
        CREATE TABLE calendar_events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            description TEXT DEFAULT '',
            start_time TEXT NOT NULL,
            end_time TEXT DEFAULT '',
            location TEXT DEFAULT '',
            reminder_minutes INTEGER DEFAULT 15,
            reminded INTEGER DEFAULT 0,
            external_uid TEXT DEFAULT '',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    conn.commit()
    return conn


async def test_email_tools_graceful_fallback_when_unconfigured(monkeypatch):
    for key in ("EMAIL_HOST", "EMAIL_PORT", "EMAIL_SMTP_HOST", "EMAIL_SMTP_PORT", "EMAIL_USER", "EMAIL_PASSWORD"):
        monkeypatch.delenv(key, raising=False)

    ok, msg = await email_tools.send_email(
        email_tools.SendEmailArgs(to="a@b.com", subject="Hi", body="Hello")
    )
    assert ok is False
    assert "not configured" in msg.lower()

    ok, msg = await email_tools.search_email(email_tools.SearchEmailArgs(query="invoice"))
    assert ok is True
    assert "not configured" in msg.lower()

    ok, msg = await email_tools.read_unread_emails(email_tools.ReadUnreadEmailsArgs())
    assert ok is True
    assert "not configured" in msg.lower()


async def test_search_email_imap_mock(monkeypatch):
    monkeypatch.setenv("EMAIL_HOST", "imap.example.com")
    monkeypatch.setenv("EMAIL_PORT", "993")
    monkeypatch.setenv("EMAIL_USER", "me@example.com")
    monkeypatch.setenv("EMAIL_PASSWORD", "secret")

    raw = _raw_email("Alice <alice@example.com>", "Q4 Invoice", "Please review the attached Q4 invoice.")
    fake_imap = mock.MagicMock()
    fake_imap.select.return_value = ("OK", [b"1"])
    fake_imap.search.return_value = ("OK", [b"42"])
    fake_imap.fetch.return_value = ("OK", [(b"42 (BODY[] {100})", raw)])

    with mock.patch("app.tools.email.imaplib.IMAP4_SSL", return_value=fake_imap) as imap_cls:
        ok, result = await email_tools.search_email(email_tools.SearchEmailArgs(query="Invoice", limit=5))

    assert ok is True
    imap_cls.assert_called_once_with("imap.example.com", 993, timeout=15)
    fake_imap.login.assert_called_once_with("me@example.com", "secret")
    fake_imap.select.assert_called_once_with("INBOX", readonly=True)
    fake_imap.fetch.assert_called_once_with(b"42", "(BODY.PEEK[])")
    assert "Alice <alice@example.com>" in result
    assert "Q4 Invoice" in result
    assert "Please review the attached Q4 invoice." in result


async def test_read_unread_emails_imap_mock(monkeypatch):
    monkeypatch.setenv("EMAIL_HOST", "imap.example.com")
    monkeypatch.setenv("EMAIL_USER", "me@example.com")
    monkeypatch.setenv("EMAIL_PASSWORD", "secret")

    raw = _raw_email("Bob <bob@example.com>", "Standup", "Moving standup to 10am.")
    fake_imap = mock.MagicMock()
    fake_imap.select.return_value = ("OK", [b"1"])
    fake_imap.search.return_value = ("OK", [b"7"])
    fake_imap.fetch.return_value = ("OK", [(b"7 (BODY[] {100})", raw)])

    with mock.patch("app.tools.email.imaplib.IMAP4_SSL", return_value=fake_imap):
        ok, result = await email_tools.read_unread_emails(email_tools.ReadUnreadEmailsArgs(limit=5))

    assert ok is True
    fake_imap.search.assert_called_once_with(None, "UNSEEN")
    assert "Bob <bob@example.com>" in result
    assert "Standup" in result


async def test_send_email_smtp_ssl_and_starttls(monkeypatch):
    monkeypatch.setenv("EMAIL_SMTP_HOST", "smtp.example.com")
    monkeypatch.setenv("EMAIL_USER", "me@example.com")
    monkeypatch.setenv("EMAIL_PASSWORD", "secret")

    monkeypatch.setenv("EMAIL_SMTP_PORT", "465")
    ssl_server = mock.MagicMock()
    ssl_cm = mock.MagicMock()
    ssl_cm.__enter__.return_value = ssl_server

    with mock.patch("app.tools.email.smtplib.SMTP_SSL", return_value=ssl_cm) as smtp_ssl:
        ok, msg = await email_tools.send_email(
            email_tools.SendEmailArgs(to="bob@example.com", subject="Hello", body="Test body")
        )
    assert ok is True
    assert "bob@example.com" in msg
    smtp_ssl.assert_called_once_with("smtp.example.com", 465, timeout=15)
    ssl_server.login.assert_called_once_with("me@example.com", "secret")
    ssl_server.send_message.assert_called_once()

    monkeypatch.setenv("EMAIL_SMTP_PORT", "587")
    tls_server = mock.MagicMock()
    tls_cm = mock.MagicMock()
    tls_cm.__enter__.return_value = tls_server

    with mock.patch("app.tools.email.smtplib.SMTP", return_value=tls_cm) as smtp_cls:
        ok, msg = await email_tools.send_email(
            email_tools.SendEmailArgs(to="bob@example.com", subject="Hello", body="Test body")
        )
    assert ok is True
    smtp_cls.assert_called_once_with("smtp.example.com", 587, timeout=15)
    tls_server.starttls.assert_called_once()
    tls_server.login.assert_called_once_with("me@example.com", "secret")
    tls_server.send_message.assert_called_once()


def test_parse_ics_events_handles_folding_and_escaping():
    ics = (
        "BEGIN:VCALENDAR\r\n"
        "VERSION:2.0\r\n"
        "BEGIN:VEVENT\r\n"
        "UID:evt-1@kaz\r\n"
        "SUMMARY:Design\\, Review\r\n"
        "DESCRIPTION:Line 1\\nLine\r\n"
        "  2\r\n"
        "LOCATION:Room 4B\r\n"
        "DTSTART:20261201T140000\r\n"
        "DTEND:20261201T150000\r\n"
        "END:VEVENT\r\n"
        "BEGIN:VEVENT\r\n"
        "SUMMARY:Company Holiday\r\n"
        "DTSTART;VALUE=DATE:20261225\r\n"
        "END:VEVENT\r\n"
        "END:VCALENDAR\r\n"
    )
    events = cal_mem.parse_ics_events(ics)
    assert len(events) == 2
    assert events[0]["uid"] == "evt-1@kaz"
    assert events[0]["title"] == "Design, Review"
    assert events[0]["description"] == "Line 1\nLine 2"
    assert events[0]["location"] == "Room 4B"
    assert events[0]["start_time"] == "2026-12-01 14:00"
    assert events[0]["end_time"] == "2026-12-01 15:00"
    assert events[1]["uid"] == "ics:Company Holiday:2026-12-25"
    assert events[1]["start_time"] == "2026-12-25"


async def test_sync_calendar_feed_missing_url(monkeypatch):
    monkeypatch.delenv("CALENDAR_ICS_URL", raising=False)
    ok, msg = await cal_tools.sync_calendar_feed(cal_tools.SyncCalendarFeedArgs())
    assert ok is False
    assert "not configured" in msg.lower()


async def test_sync_calendar_feed_upserts_without_duplicating(monkeypatch):
    db = _make_memory_db()
    monkeypatch.setattr(cal_mem, "get_db", lambda: db)
    monkeypatch.setenv("CALENDAR_ICS_URL", "https://calendar.example.com/feed.ics")

    ics_v1 = (
        "BEGIN:VCALENDAR\n"
        "BEGIN:VEVENT\n"
        "UID:sync-1\n"
        "SUMMARY:Weekly Sync\n"
        "LOCATION:Zoom\n"
        "DTSTART:20261202T100000\n"
        "END:VEVENT\n"
        "END:VCALENDAR\n"
    )
    ics_v2 = (
        "BEGIN:VCALENDAR\n"
        "BEGIN:VEVENT\n"
        "UID:sync-1\n"
        "SUMMARY:Weekly Sync (Updated)\n"
        "LOCATION:Google Meet\n"
        "DTSTART:20261202T110000\n"
        "END:VEVENT\n"
        "BEGIN:VEVENT\n"
        "UID:sync-2\n"
        "SUMMARY:1:1 Chat\n"
        "DTSTART:20261203T150000\n"
        "END:VEVENT\n"
        "END:VCALENDAR\n"
    )

    payloads = [ics_v1, ics_v2]

    class FakeClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

        async def get(self, url, **kwargs):
            req = httpx.Request("GET", url)
            return httpx.Response(200, text=payloads.pop(0), request=req)

    with mock.patch("httpx.AsyncClient", FakeClient):
        ok1, msg1 = await cal_tools.sync_calendar_feed(cal_tools.SyncCalendarFeedArgs())
        ok2, msg2 = await cal_tools.sync_calendar_feed(cal_tools.SyncCalendarFeedArgs())

    assert ok1 is True
    assert "1 added, 0 updated" in msg1
    assert ok2 is True
    assert "1 added, 1 updated" in msg2

    rows = db.execute("SELECT external_uid, title, location, start_time FROM calendar_events ORDER BY external_uid").fetchall()
    assert len(rows) == 2
    assert tuple(rows[0]) == ("sync-1", "Weekly Sync (Updated)", "Google Meet", "2026-12-02 11:00")
    assert tuple(rows[1]) == ("sync-2", "1:1 Chat", "", "2026-12-03 15:00")
