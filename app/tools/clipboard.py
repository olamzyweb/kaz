"""Clipboard tools."""
from __future__ import annotations
from pydantic import BaseModel
from app.desktop.clipboard import get_clipboard, set_clipboard, get_selected_text

class SetClipboardArgs(BaseModel):
    text: str

class EmptyArgs(BaseModel):
    pass

async def get_clipboard_tool(args: EmptyArgs):
    text = get_clipboard()
    return True, text[:5000] if text else "(clipboard empty)"

async def set_clipboard_tool(args: SetClipboardArgs):
    ok = set_clipboard(args.text)
    return ok, "Clipboard updated." if ok else "Failed to set clipboard"

async def get_selected_text_tool(args: EmptyArgs):
    text = await get_selected_text()
    return True, text[:5000]
