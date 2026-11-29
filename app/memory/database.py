"""SQLite database for KAZ AI."""
from __future__ import annotations
import sqlite3
from pathlib import Path
from app.core.config import get_config

def get_db(path: Path | None = None) -> sqlite3.Connection:
    cfg = get_config()
    db_path = Path(path) if path else cfg.db_path
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    # ensure tables
    conn.executescript("""
    CREATE TABLE IF NOT EXISTS conversations (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        title TEXT,
        created_at TEXT DEFAULT (datetime('now'))
    );
    CREATE TABLE IF NOT EXISTS messages (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        conversation_id INTEGER,
        role TEXT,
        content TEXT,
        created_at TEXT DEFAULT (datetime('now')),
        FOREIGN KEY(conversation_id) REFERENCES conversations(id)
    );
    CREATE TABLE IF NOT EXISTS tasks (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        title TEXT NOT NULL,
        description TEXT,
        created_at TEXT DEFAULT (datetime('now')),
        due_at TEXT,
        priority INTEGER DEFAULT 1,
        completed INTEGER DEFAULT 0,
        recurrence TEXT,
        notification_status TEXT
    );
    CREATE TABLE IF NOT EXISTS memories (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        content TEXT NOT NULL,
        category TEXT DEFAULT 'general',
        importance INTEGER DEFAULT 1,
        created_at TEXT DEFAULT (datetime('now')),
        updated_at TEXT DEFAULT (datetime('now')),
        source TEXT DEFAULT 'user',
        tags TEXT DEFAULT ''
    );
    CREATE TABLE IF NOT EXISTS notes (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        title TEXT NOT NULL,
        content TEXT NOT NULL,
        tags TEXT DEFAULT '',
        created_at TEXT DEFAULT (datetime('now')),
        updated_at TEXT DEFAULT (datetime('now')),
        archived INTEGER DEFAULT 0
    );
    CREATE TABLE IF NOT EXISTS timers (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        kind TEXT NOT NULL,                 -- 'timer' | 'alarm'
        label TEXT NOT NULL,
        target_ts REAL NOT NULL,            -- unix epoch seconds when it fires
        duration_s INTEGER,                 -- original length (timers), for the HUD progress ring
        status TEXT NOT NULL DEFAULT 'active',  -- active | done | cancelled | missed
        created_at TEXT DEFAULT (datetime('now'))
    );
    CREATE TABLE IF NOT EXISTS projects (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL UNIQUE,
        path TEXT,
        description TEXT,
        technologies TEXT DEFAULT ''
    );
    """)
    conn.commit()
    return conn
