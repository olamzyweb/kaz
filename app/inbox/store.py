"""Triage state: which messages were already surfaced and drafted.

Stored in SQLite through the existing app.memory.database.get_db helper,
the same store the task and memory features use. A db_path can be passed
for tests so triage tests never touch the real KAZ database.
"""
from __future__ import annotations

import sqlite3
from pathlib import Path

from .models import Draft

_SCHEMA = """
CREATE TABLE IF NOT EXISTS inbox_surfaced (
    message_id TEXT PRIMARY KEY,
    subject TEXT,
    sender TEXT,
    score INTEGER,
    category TEXT,
    surfaced_at TEXT DEFAULT (datetime('now'))
);
CREATE TABLE IF NOT EXISTS inbox_drafts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    message_id TEXT NOT NULL UNIQUE,
    recipient TEXT,
    subject TEXT,
    body TEXT,
    compose_url TEXT,
    status TEXT DEFAULT 'draft',
    created_at TEXT DEFAULT (datetime('now'))
);
"""


class InboxStore:
    def __init__(self, db_path: Path | str | None = None):
        self._db_path = Path(db_path) if db_path else None
        self._conn: sqlite3.Connection | None = None

    def _conn_for(self) -> sqlite3.Connection:
        if self._db_path is not None:
            if self._db_path == Path(":memory:"):
                if self._conn is None:
                    self._conn = sqlite3.connect(":memory:")
                    self._conn.row_factory = sqlite3.Row
                conn = self._conn
            else:
                self._db_path.parent.mkdir(parents=True, exist_ok=True)
                conn = sqlite3.connect(str(self._db_path))
                conn.row_factory = sqlite3.Row
        else:
            from app.memory.database import get_db
            conn = get_db()
        conn.executescript(_SCHEMA)
        conn.commit()
        return conn

    def _close(self, conn: sqlite3.Connection) -> None:
        if self._db_path is None or (self._db_path and str(self._db_path) != ":memory:"):
            conn.close()

    def is_surfaced(self, message_id: str) -> bool:
        conn = self._conn_for()
        row = conn.execute("SELECT 1 FROM inbox_surfaced WHERE message_id = ?", (message_id,)).fetchone()
        self._close(conn)
        return row is not None

    def mark_surfaced(self, message_id: str, subject: str, sender: str, score: int, category: str) -> None:
        conn = self._conn_for()
        conn.execute(
            "INSERT OR IGNORE INTO inbox_surfaced(message_id, subject, sender, score, category) "
            "VALUES (?,?,?,?,?)",
            (message_id, subject, sender, score, category),
        )
        conn.commit()
        self._close(conn)

    def save_draft(self, draft: Draft) -> Draft:
        conn = self._conn_for()
        cur = conn.execute(
            "INSERT OR REPLACE INTO inbox_drafts(message_id, recipient, subject, body, compose_url, status) "
            "VALUES (?,?,?,?,?,?)",
            (draft.message_id, draft.to, draft.subject, draft.body, draft.compose_url, draft.status),
        )
        conn.commit()
        draft.id = cur.lastrowid
        self._close(conn)
        return draft

    def list_drafts(self, status: str = "draft") -> list[Draft]:
        conn = self._conn_for()
        rows = conn.execute(
            "SELECT * FROM inbox_drafts WHERE status = ? ORDER BY id DESC", (status,)
        ).fetchall()
        self._close(conn)
        return [Draft(id=r["id"], message_id=r["message_id"], to=r["recipient"],
                      subject=r["subject"], body=r["body"],
                      compose_url=r["compose_url"], status=r["status"]) for r in rows]

    def list_surfaced(self, limit: int = 50) -> list[dict]:
        conn = self._conn_for()
        rows = conn.execute(
            "SELECT * FROM inbox_surfaced ORDER BY surfaced_at DESC LIMIT ?", (limit,)
        ).fetchall()
        self._close(conn)
        return [dict(r) for r in rows]
