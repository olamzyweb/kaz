"""Contact and follow-up tools backed by ContactStore."""
from __future__ import annotations
from typing import Optional
from pydantic import BaseModel
from app.memory.contacts import ContactStore

store = ContactStore()


class SaveContactArgs(BaseModel):
    name: str
    email: str = ""
    phone: str = ""
    notes: str = ""
    last_contacted_at: Optional[str] = None


class FindContactArgs(BaseModel):
    query: str = ""
    limit: int = 10


class ScheduleFollowupArgs(BaseModel):
    topic: str
    contact_id: Optional[int] = None
    contact_name: Optional[str] = None
    due_at: Optional[str] = None


class ListFollowupsArgs(BaseModel):
    include_completed: bool = False
    contact_id: Optional[int] = None
    limit: int = 20


class CompleteFollowupArgs(BaseModel):
    followup_id: int


async def save_contact(args: SaveContactArgs):
    cid = store.upsert_contact(
        name=args.name,
        email=args.email,
        phone=args.phone,
        notes=args.notes,
        last_contacted_at=args.last_contacted_at,
    )
    return True, f"Saved contact id={cid}: {args.name}"


async def find_contact_tool(args: FindContactArgs):
    matches = store.find_contact(query=args.query, limit=args.limit)
    if not matches:
        return True, "No matching contacts."
    lines = [
        f"{c['id']}: {c['name']} | email={c['email'] or '-'} | phone={c['phone'] or '-'} | notes={c['notes'] or '-'}"
        for c in matches
    ]
    return True, "\n".join(lines)


async def schedule_followup(args: ScheduleFollowupArgs):
    cid = args.contact_id
    if cid is None:
        if not args.contact_name or not args.contact_name.strip():
            return False, "Provide contact_id or contact_name."
        matches = store.find_contact(query=args.contact_name.strip(), limit=1)
        if matches:
            cid = matches[0]["id"]
        else:
            cid = store.upsert_contact(name=args.contact_name.strip())

    try:
        fid = store.add_followup(contact_id=cid, topic=args.topic, due_at=args.due_at)
    except ValueError as e:
        return False, str(e)
    return True, f"Follow-up scheduled id={fid} for contact_id={cid}: {args.topic} (due {args.due_at or 'unspecified'})"


async def list_followups_tool(args: ListFollowupsArgs):
    items = store.list_followups(
        include_completed=args.include_completed,
        contact_id=args.contact_id,
        limit=args.limit,
    )
    if not items:
        return True, "No follow-ups."
    lines = [
        f"{f['id']}: [{f['contact_name'] or f['contact_id']}] {f['topic']} | due={f['due_at'] or 'none'} | completed={bool(f['completed'])}"
        for f in items
    ]
    return True, "\n".join(lines)


async def complete_followup_tool(args: CompleteFollowupArgs):
    ok = store.complete_followup(args.followup_id)
    if not ok:
        return False, f"Follow-up {args.followup_id} not found."
    return True, f"Completed follow-up {args.followup_id}"
