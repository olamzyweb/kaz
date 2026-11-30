"""Unified contact and follow-up memory backed by SQLite."""
from __future__ import annotations
import sqlite3
from typing import Any, Dict, List, Optional
from app.memory.database import get_db

_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS contacts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    email TEXT DEFAULT '',
    phone TEXT DEFAULT '',
    notes TEXT DEFAULT '',
    last_contacted_at TEXT,
    created_at TEXT DEFAULT (datetime('now'))
);
CREATE TABLE IF NOT EXISTS followups (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    contact_id INTEGER NOT NULL,
    topic TEXT NOT NULL,
    due_at TEXT,
    completed INTEGER DEFAULT 0,
    created_at TEXT DEFAULT (datetime('now')),
    FOREIGN KEY(contact_id) REFERENCES contacts(id)
);
"""


class ContactStore:
    def __init__(self, db_path=None):
        self.db_path = db_path
        self._conn: Optional[sqlite3.Connection] = None

    def _get_conn(self) -> sqlite3.Connection:
        if self.db_path == ":memory:":
            if self._conn is None:
                self._conn = get_db(self.db_path)
                self._conn.executescript(_SCHEMA_SQL)
                self._conn.commit()
            return self._conn
        conn = get_db(self.db_path)
        conn.executescript(_SCHEMA_SQL)
        conn.commit()
        return conn

    def _close_conn(self, conn: sqlite3.Connection) -> None:
        if self.db_path != ":memory:":
            conn.close()

    def upsert_contact(
        self,
        name: str,
        email: str = "",
        phone: str = "",
        notes: str = "",
        last_contacted_at: Optional[str] = None,
    ) -> int:
        conn = self._get_conn()
        try:
            cur = conn.cursor()
            row = cur.execute(
                """
                SELECT * FROM contacts
                WHERE LOWER(name) = LOWER(?)
                   OR (? != '' AND LOWER(email) = LOWER(?))
                   OR (? != '' AND phone = ?)
                LIMIT 1
                """,
                (name.strip(), email.strip(), email.strip(), phone.strip(), phone.strip()),
            ).fetchone()

            if row:
                existing = dict(row)
                new_email = email.strip() or existing["email"] or ""
                new_phone = phone.strip() or existing["phone"] or ""
                new_notes = notes.strip() or existing["notes"] or ""
                new_last = last_contacted_at if last_contacted_at is not None else existing["last_contacted_at"]
                cur.execute(
                    """
                    UPDATE contacts
                    SET name = ?, email = ?, phone = ?, notes = ?, last_contacted_at = ?
                    WHERE id = ?
                    """,
                    (name.strip() or existing["name"], new_email, new_phone, new_notes, new_last, existing["id"]),
                )
                conn.commit()
                return existing["id"]

            cur.execute(
                """
                INSERT INTO contacts (name, email, phone, notes, last_contacted_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (name.strip(), email.strip(), phone.strip(), notes.strip(), last_contacted_at),
            )
            conn.commit()
            return int(cur.lastrowid)
        finally:
            self._close_conn(conn)

    def find_contact(self, query: str = "", limit: int = 10) -> List[Dict[str, Any]]:
        conn = self._get_conn()
        try:
            cur = conn.cursor()
            q = query.strip()
            if not q:
                rows = cur.execute(
                    "SELECT * FROM contacts ORDER BY id DESC LIMIT ?",
                    (limit,),
                ).fetchall()
            else:
                pattern = f"%{q}%"
                rows = cur.execute(
                    """
                    SELECT * FROM contacts
                    WHERE name LIKE ? OR email LIKE ? OR phone LIKE ? OR notes LIKE ?
                    ORDER BY last_contacted_at IS NULL, last_contacted_at DESC, id DESC
                    LIMIT ?
                    """,
                    (pattern, pattern, pattern, pattern, limit),
                ).fetchall()
            return [dict(r) for r in rows]
        finally:
            self._close_conn(conn)

    def add_followup(self, contact_id: int, topic: str, due_at: Optional[str] = None) -> int:
        conn = self._get_conn()
        try:
            cur = conn.cursor()
            exists = cur.execute("SELECT id FROM contacts WHERE id = ?", (contact_id,)).fetchone()
            if not exists:
                raise ValueError(f"Contact {contact_id} not found")
            cur.execute(
                "INSERT INTO followups (contact_id, topic, due_at) VALUES (?, ?, ?)",
                (contact_id, topic.strip(), due_at),
            )
            conn.commit()
            return int(cur.lastrowid)
        finally:
            self._close_conn(conn)

    def list_followups(
        self,
        include_completed: bool = False,
        contact_id: Optional[int] = None,
        limit: int = 50,
    ) -> List[Dict[str, Any]]:
        conn = self._get_conn()
        try:
            clauses = []
            params: List[Any] = []
            if not include_completed:
                clauses.append("f.completed = 0")
            if contact_id is not None:
                clauses.append("f.contact_id = ?")
                params.append(contact_id)
            where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
            params.append(limit)
            rows = conn.execute(
                f"""
                SELECT f.*, c.name AS contact_name, c.email AS contact_email, c.phone AS contact_phone
                FROM followups f
                LEFT JOIN contacts c ON f.contact_id = c.id
                {where}
                ORDER BY f.completed ASC, f.due_at IS NULL, f.due_at ASC, f.id DESC
                LIMIT ?
                """,
                params,
            ).fetchall()
            return [dict(r) for r in rows]
        finally:
            self._close_conn(conn)

    def complete_followup(self, followup_id: int) -> bool:
        conn = self._get_conn()
        try:
            cur = conn.cursor()
            cur.execute("UPDATE followups SET completed = 1 WHERE id = ?", (followup_id,))
            conn.commit()
            return cur.rowcount > 0
        finally:
            self._close_conn(conn)
