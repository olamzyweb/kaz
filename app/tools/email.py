"""Email tools: IMAP reading/searching and SMTP sending."""
from __future__ import annotations

import asyncio
import email as email_lib
from email.header import decode_header
from email.message import EmailMessage
import imaplib
import os
import smtplib
from typing import Optional

from pydantic import BaseModel, Field


class SendEmailArgs(BaseModel):
    to: str
    subject: str
    body: str


class SearchEmailArgs(BaseModel):
    query: str
    limit: int = Field(default=10, ge=1, le=50)
    folder: str = Field(default="INBOX")


class ReadUnreadEmailsArgs(BaseModel):
    limit: int = Field(default=10, ge=1, le=50)
    folder: str = Field(default="INBOX")


def _imap_config() -> Optional[tuple[str, int, str, str]]:
    host = os.environ.get("EMAIL_HOST", "").strip()
    user = os.environ.get("EMAIL_USER", "").strip()
    password = os.environ.get("EMAIL_PASSWORD", "").strip()
    if not (host and user and password):
        return None
    port_raw = os.environ.get("EMAIL_PORT", "993").strip() or "993"
    return host, int(port_raw), user, password


def _smtp_config() -> Optional[tuple[str, int, str, str]]:
    host = os.environ.get("EMAIL_SMTP_HOST", "").strip()
    user = os.environ.get("EMAIL_USER", "").strip()
    password = os.environ.get("EMAIL_PASSWORD", "").strip()
    if not (host and user and password):
        return None
    port_raw = os.environ.get("EMAIL_SMTP_PORT", "465").strip() or "465"
    return host, int(port_raw), user, password


def _decode_mime_header(value: Optional[str]) -> str:
    if not value:
        return ""
    parts = []
    for chunk, charset in decode_header(value):
        if isinstance(chunk, bytes):
            parts.append(chunk.decode(charset or "utf-8", errors="replace"))
        else:
            parts.append(chunk)
    return "".join(parts).strip()


def _extract_body_preview(msg: email_lib.message.Message, max_len: int = 200) -> str:
    text = ""
    if msg.is_multipart():
        for part in msg.walk():
            ctype = part.get_content_type()
            disp = str(part.get("Content-Disposition") or "")
            if ctype == "text/plain" and "attachment" not in disp.lower():
                payload = part.get_payload(decode=True)
                if payload is not None:
                    charset = part.get_content_charset() or "utf-8"
                    text = payload.decode(charset, errors="replace")
                    break
    else:
        payload = msg.get_payload(decode=True)
        if payload is not None:
            charset = msg.get_content_charset() or "utf-8"
            text = payload.decode(charset, errors="replace")
    clean = " ".join(text.split())
    if len(clean) > max_len:
        return clean[: max_len - 3] + "..."
    return clean


def _fetch_imap_messages(
    host: str,
    port: int,
    user: str,
    password: str,
    folder: str,
    criteria: str,
    limit: int,
) -> list[dict]:
    conn = imaplib.IMAP4_SSL(host, port, timeout=15)
    try:
        conn.login(user, password)
        status, _ = conn.select(folder, readonly=True)
        if status != "OK":
            raise RuntimeError(f"Could not select folder '{folder}'")
        status, data = conn.search(None, criteria)
        if status != "OK" or not data or not data[0]:
            return []
        ids = data[0].split()
        recent_ids = list(reversed(ids[-limit:]))
        results = []
        for msg_id in recent_ids:
            status, msg_data = conn.fetch(msg_id, "(BODY.PEEK[])")
            if status != "OK" or not msg_data:
                continue
            raw = None
            for item in msg_data:
                if isinstance(item, tuple) and len(item) >= 2 and isinstance(item[1], (bytes, bytearray)):
                    raw = bytes(item[1])
                    break
            if raw is None:
                continue
            parsed = email_lib.message_from_bytes(raw)
            results.append({
                "from": _decode_mime_header(parsed.get("From")),
                "subject": _decode_mime_header(parsed.get("Subject")) or "(No subject)",
                "date": (parsed.get("Date") or "").strip(),
                "preview": _extract_body_preview(parsed),
            })
        return results
    finally:
        try:
            conn.logout()
        except Exception:
            pass


def _format_messages(messages: list[dict], empty_msg: str) -> str:
    if not messages:
        return empty_msg
    lines = []
    for i, m in enumerate(messages, 1):
        preview = f" - {m['preview']}" if m["preview"] else ""
        date = f" ({m['date']})" if m["date"] else ""
        lines.append(f"{i}. From: {m['from']} | Subject: {m['subject']}{date}{preview}")
    return "\n".join(lines)


def _send_smtp_message(
    host: str,
    port: int,
    user: str,
    password: str,
    to: str,
    subject: str,
    body: str,
) -> None:
    msg = EmailMessage()
    msg["From"] = user
    msg["To"] = to
    msg["Subject"] = subject
    msg.set_content(body)

    if port == 587:
        with smtplib.SMTP(host, port, timeout=15) as server:
            server.ehlo()
            server.starttls()
            server.ehlo()
            server.login(user, password)
            server.send_message(msg)
    else:
        with smtplib.SMTP_SSL(host, port, timeout=15) as server:
            server.login(user, password)
            server.send_message(msg)


async def send_email(args: SendEmailArgs):
    cfg = _smtp_config()
    if cfg is None:
        return (
            False,
            "Email sending is not configured. Set EMAIL_SMTP_HOST, EMAIL_USER, and EMAIL_PASSWORD environment variables.",
        )
    host, port, user, password = cfg
    try:
        await asyncio.to_thread(
            _send_smtp_message, host, port, user, password, args.to, args.subject, args.body
        )
        return True, f"Email sent to {args.to} (Subject: {args.subject})."
    except Exception as exc:
        return False, f"Failed to send email: {exc}"


async def search_email(args: SearchEmailArgs):
    cfg = _imap_config()
    if cfg is None:
        return (
            True,
            f"Email search is not configured (set EMAIL_HOST, EMAIL_USER, and EMAIL_PASSWORD). Could not search for '{args.query}'.",
        )
    host, port, user, password = cfg
    q = args.query.strip().replace('"', '\\"')
    criteria = "ALL" if not q or q == "*" else f'OR (SUBJECT "{q}") (OR (FROM "{q}") (BODY "{q}"))'
    try:
        messages = await asyncio.to_thread(
            _fetch_imap_messages, host, port, user, password, args.folder, criteria, args.limit
        )
        return True, _format_messages(messages, f"No emails found matching '{args.query}'.")
    except Exception as exc:
        return False, f"Failed to search email: {exc}"


async def read_unread_emails(args: ReadUnreadEmailsArgs):
    cfg = _imap_config()
    if cfg is None:
        return (
            True,
            "Email reading is not configured. Set EMAIL_HOST, EMAIL_USER, and EMAIL_PASSWORD environment variables.",
        )
    host, port, user, password = cfg
    try:
        messages = await asyncio.to_thread(
            _fetch_imap_messages, host, port, user, password, args.folder, "UNSEEN", args.limit
        )
        return True, _format_messages(messages, "No unread emails.")
    except Exception as exc:
        return False, f"Failed to read unread emails: {exc}"
