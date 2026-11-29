"""Control socket between the hotkey command (`kaz-ai toggle`) and the long-lived daemon.

Protocol: one line in ("toggle" | "status" | "quit"), one line out. Unix socket, owner-only.
"""
from __future__ import annotations
import asyncio
import os
import socket
import subprocess
import sys
import time
from pathlib import Path
from typing import Awaitable, Callable

SOCK_PATH = os.path.join(os.environ.get("XDG_RUNTIME_DIR", "/tmp"), "kaz-ai.sock")
PROJECT_ROOT = Path(__file__).resolve().parents[2]

def send_command(cmd: str, timeout: float = 2.0) -> str | None:
    """Send a command to the daemon. Returns its reply, or None if no daemon is listening."""
    try:
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as s:
            s.settimeout(timeout)
            s.connect(SOCK_PATH)
            s.sendall((cmd + "\n").encode())
            return s.recv(256).decode().strip()
    except OSError:
        return None

def daemon_running() -> bool:
    return send_command("status", timeout=0.5) is not None

def spawn_daemon() -> None:
    subprocess.Popen(
        [sys.executable, "-m", "app.main", "start", "--daemon"],
        cwd=str(PROJECT_ROOT), start_new_session=True,
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )

async def wait_for_daemon(timeout: float = 20.0) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if daemon_running():
            return True
        await asyncio.sleep(0.3)
    return False

async def serve(handler: Callable[[str], Awaitable[str]]):
    """Start the control server. `handler(cmd)` returns the reply line."""
    try:
        os.unlink(SOCK_PATH)
    except FileNotFoundError:
        pass

    async def on_conn(reader: asyncio.StreamReader, writer: asyncio.StreamWriter):
        try:
            line = (await asyncio.wait_for(reader.readline(), 2.0)).decode().strip()
            reply = await handler(line)
            writer.write((reply + "\n").encode())
            await writer.drain()
        except Exception:
            pass
        finally:
            writer.close()

    server = await asyncio.start_unix_server(on_conn, path=SOCK_PATH)
    os.chmod(SOCK_PATH, 0o600)
    return server
