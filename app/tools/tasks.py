"""Tasks / reminders backed by SQLite."""
from __future__ import annotations
from pydantic import BaseModel
from app.memory.tasks import TaskStore

store = TaskStore()

class CreateReminderArgs(BaseModel):
    title: str
    description: str = ""
    due_at: str | None = None  # ISO 8601

class ListRemindersArgs(BaseModel):
    pass

class CompleteReminderArgs(BaseModel):
    id: int

async def create_reminder(args: CreateReminderArgs):
    rid = store.create(args.title, args.description, args.due_at)
    return True, f"Reminder created id={rid}: {args.title} due {args.due_at or 'no due date'}"

async def list_reminders(args: ListRemindersArgs):
    tasks = store.list()
    if not tasks:
        return True, "No reminders."
    lines = [f"{t['id']}: {t['title']} due {t['due_at']} completed={t['completed']}" for t in tasks]
    return True, "\n".join(lines)

async def complete_reminder(args: CompleteReminderArgs):
    store.complete(args.id)
    return True, f"Completed reminder {args.id}"
