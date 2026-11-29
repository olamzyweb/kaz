"""Conversation history."""
from __future__ import annotations
from app.memory.database import get_db

class ConversationStore:
    def create(self, title: str = "New conversation") -> int:
        conn = get_db()
        cur = conn.execute("INSERT INTO conversations(title) VALUES (?)", (title,))
        conn.commit()
        return cur.lastrowid

    def add_message(self, conversation_id: int, role: str, content: str):
        conn = get_db()
        conn.execute("INSERT INTO messages(conversation_id, role, content) VALUES (?,?,?)", (conversation_id, role, content))
        conn.commit()

    def list(self, limit: int = 20):
        conn = get_db()
        cur = conn.execute("SELECT * FROM conversations ORDER BY id DESC LIMIT ?", (limit,))
        return [dict(r) for r in cur.fetchall()]

    def clear(self):
        conn = get_db()
        conn.execute("DELETE FROM messages")
        conn.execute("DELETE FROM conversations")
        conn.commit()
