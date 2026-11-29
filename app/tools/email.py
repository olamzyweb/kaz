"""Email tools — stub requiring confirmation."""
from __future__ import annotations
from pydantic import BaseModel

class SendEmailArgs(BaseModel):
    to: str
    subject: str
    body: str

class SearchEmailArgs(BaseModel):
    query: str

async def send_email(args: SendEmailArgs):
    # In real impl, use OAuth + provider; for now flag confirmation
    return False, f"[Draft] To: {args.to} Subject: {args.subject}\n{args.body}\n— Requires confirmation before sending."

async def search_email(args: SearchEmailArgs):
    return True, f"[Email search not configured — would search for '{args.query}']"
