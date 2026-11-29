"""Application tools."""
from __future__ import annotations
from pydantic import BaseModel, Field
from app.desktop.applications import ApplicationManager

manager = ApplicationManager()

class OpenApplicationArgs(BaseModel):
    application: str = Field(description="App name or alias e.g. chrome, vscode, files")

class CloseApplicationArgs(BaseModel):
    application: str

async def open_application(args: OpenApplicationArgs):
    return await manager.open(args.application)

async def close_application(args: CloseApplicationArgs):
    return await manager.close(args.application)

async def check_application(args: OpenApplicationArgs):
    from app.desktop.applications import ApplicationManager
    m = ApplicationManager()
    info = m.resolve(args.application)
    cmd = info["command"] if info else args.application
    running = m.is_running(cmd)
    installed = m.is_installed(cmd)
    return {"ok": True, "result": f"installed={installed} running={running} command={cmd}"}
