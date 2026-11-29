"""Persistent Memory Store for KAZ AI — categorized memories, notes, tasks, projects."""
from __future__ import annotations
import sqlite3
from typing import Optional, List, Dict, Any
from app.memory.database import get_db

class MemoryStore:
    def __init__(self, db_path=None):
        self.db_path = db_path
        self._conn = None

    def _get_conn(self):
        if self.db_path == ":memory:":
            if self._conn is None:
                self._conn = get_db(self.db_path)
            return self._conn
        return get_db(self.db_path)

    def _close_conn(self, conn):
        if self.db_path != ":memory:":
            conn.close()

    def add_memory(self, content: str, category: str = "general", importance: int = 1, tags: str = "") -> int:
        conn = self._get_conn()
        cur = conn.cursor()
        cur.execute(
            "INSERT INTO memories (content, category, importance, tags) VALUES (?, ?, ?, ?)",
            (content, category, importance, tags)
        )
        conn.commit()
        mem_id = cur.lastrowid
        self._close_conn(conn)
        return mem_id

    def search_memories(self, query: str, limit: int = 5) -> List[Dict[str, Any]]:
        conn = self._get_conn()
        cur = conn.cursor()
        pattern = f"%{query}%"
        cur.execute(
            "SELECT * FROM memories WHERE content LIKE ? OR category LIKE ? OR tags LIKE ? ORDER BY importance DESC, id DESC LIMIT ?",
            (pattern, pattern, pattern, limit)
        )
        rows = [dict(r) for r in cur.fetchall()]
        self._close_conn(conn)
        return rows

    def get_all_memories(self, limit: int = 20) -> List[Dict[str, Any]]:
        conn = self._get_conn()
        cur = conn.cursor()
        cur.execute("SELECT * FROM memories ORDER BY id DESC LIMIT ?", (limit,))
        rows = [dict(r) for r in cur.fetchall()]
        self._close_conn(conn)
        return rows

    def delete_memory(self, memory_id: int) -> bool:
        conn = self._get_conn()
        cur = conn.cursor()
        cur.execute("DELETE FROM memories WHERE id = ?", (memory_id,))
        count = cur.rowcount
        conn.commit()
        self._close_conn(conn)
        return count > 0

    def add_note(self, title: str, content: str, tags: str = "") -> int:
        conn = self._get_conn()
        cur = conn.cursor()
        cur.execute(
            "INSERT INTO notes (title, content, tags) VALUES (?, ?, ?)",
            (title, content, tags)
        )
        conn.commit()
        note_id = cur.lastrowid
        self._close_conn(conn)
        return note_id

    def search_notes(self, query: str, limit: int = 5) -> List[Dict[str, Any]]:
        conn = self._get_conn()
        cur = conn.cursor()
        pattern = f"%{query}%"
        cur.execute(
            "SELECT * FROM notes WHERE (title LIKE ? OR content LIKE ? OR tags LIKE ?) AND archived = 0 ORDER BY id DESC LIMIT ?",
            (pattern, pattern, pattern, limit)
        )
        rows = [dict(r) for r in cur.fetchall()]
        self._close_conn(conn)
        return rows

    def add_project(self, name: str, path: str = "", description: str = "", technologies: str = "") -> int:
        conn = self._get_conn()
        cur = conn.cursor()
        cur.execute(
            "INSERT OR REPLACE INTO projects (name, path, description, technologies) VALUES (?, ?, ?, ?)",
            (name, path, description, technologies)
        )
        conn.commit()
        proj_id = cur.lastrowid
        self._close_conn(conn)
        return proj_id

    def get_project(self, name: str) -> Optional[Dict[str, Any]]:
        conn = self._get_conn()
        cur = conn.cursor()
        cur.execute("SELECT * FROM projects WHERE name LIKE ? LIMIT 1", (f"%{name}%",))
        row = cur.fetchone()
        self._close_conn(conn)
        return dict(row) if row else None
