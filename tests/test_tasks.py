import tempfile
from pathlib import Path
from app.memory.database import get_db

def test_task_crud(tmp_path: Path = None):
    # use temp db
    import pathlib, os
    db = Path(tempfile.mktemp(suffix=".db"))
    conn = get_db(db)
    conn.execute("INSERT INTO tasks(title, description, due_at) VALUES (?,?,?)", ("Test", "desc", "2026-09-26"))
    conn.commit()
    cur = conn.execute("SELECT * FROM tasks WHERE title='Test'")
    rows = cur.fetchall()
    assert len(rows) == 1
    assert rows[0]["title"] == "Test"
    conn.execute("UPDATE tasks SET completed=1 WHERE title='Test'")
    conn.commit()
    cur = conn.execute("SELECT completed FROM tasks WHERE title='Test'")
    assert cur.fetchone()["completed"] == 1
    conn.close()
    db.unlink(missing_ok=True)
