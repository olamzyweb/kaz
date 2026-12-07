"""The setup window (`kaz-ai setup`): a private page on 127.0.0.1 for the user's name and API keys.

Keys go to Windows Credential Manager (app/setup/credentials.py) after a quick check with their provider; the
page only ever gets back a hint of a saved key, never the key. Every API call needs the one-time token from
the URL fragment in the X-Setup-Token header (a custom header, so other sites can't make these requests), and
the Host must be this server's own address (stops DNS rebinding). The window opens as an Edge app window
with its own profile; closing it ends the server.
"""
from __future__ import annotations
import asyncio
import hashlib
import hmac
import json
import os
import re
import secrets
import shutil
import subprocess
from pathlib import Path

from aiohttp import web

from app.core.config import DATA_DIR, USER_CONFIG, get_config
from app.core.logging import get_logger
from app.setup import checks, credentials
from app.setup.user_config import set_user_name

log = get_logger("kaz-ai.setup")
WEB_DIR = Path(__file__).parent / "web"
DONE_FLAG = DATA_DIR / "setup_done"
IDLE_LIMIT = 30 * 60
MAX_KEY = 500
FIELDS = [
    {"env": "GROQ_API_KEY", "label": "Groq", "tag": "Recommended",
     "note": "Fast answers and speech recognition.", "url": "https://console.groq.com/keys"},
    {"env": "GEMINI_API_KEY", "label": "Google Gemini", "tag": "Recommended",
     "note": "Screen Assist, reading your screen and grounded web answers.", "url": "https://aistudio.google.com/apikey"},
    {"env": "OPENROUTER_API_KEY", "label": "OpenRouter", "tag": "Optional",
     "note": "Extra fallback models when the others are busy.", "url": "https://openrouter.ai/keys"},
    {"env": "SPOTIFY_CLIENT_ID", "label": "Spotify client ID", "tag": "Optional",
     "note": "Search and play music on Spotify.", "url": "https://developer.spotify.com/dashboard"},
    {"env": "SPOTIFY_CLIENT_SECRET", "label": "Spotify client secret", "tag": "Optional", "note": "", "url": ""},
]
_ENVS = {f["env"] for f in FIELDS}


def needs_setup() -> bool:
    """First run: no cloud key from any source and the user hasn't finished or skipped setup yet."""
    return not DONE_FLAG.exists() and not any(os.environ.get(n) for n in credentials.NAMES)


class SetupServer:
    def __init__(self, store=credentials, checker=checks.check, config_path: Path = USER_CONFIG,
                 done_flag: Path = DONE_FLAG, port: int = 0):
        self.store, self.checker, self.config_path, self.done_flag = store, checker, config_path, done_flag
        self.port = port
        self.token = secrets.token_urlsafe(32)
        self.finished = asyncio.Event()
        self._idem: dict[str, tuple[str, dict]] = {}
        self._lock = asyncio.Lock()
        self._runner: web.AppRunner | None = None
        self._last_seen = 0.0

    # ---- guard ----
    def _allowed(self, request: web.Request) -> bool:
        self._last_seen = asyncio.get_running_loop().time()
        return (request.host == f"127.0.0.1:{self.port}"
                and hmac.compare_digest(request.headers.get("X-Setup-Token", ""), self.token))

    @staticmethod
    def _deny() -> web.Response:
        return web.json_response({"error": "forbidden"}, status=403)

    # ---- pages ----
    async def _index(self, request: web.Request) -> web.StreamResponse:
        if request.host != f"127.0.0.1:{self.port}":
            return self._deny()
        return web.FileResponse(WEB_DIR / "index.html", headers={
            "Cache-Control": "no-store", "Referrer-Policy": "no-referrer", "X-Frame-Options": "DENY",
            "X-Content-Type-Options": "nosniff",
            "Content-Security-Policy": "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; "
                                       "connect-src 'self'; img-src data:; base-uri 'none'; form-action 'none'"})

    def _state(self) -> dict:
        fields = []
        for f in FIELDS:
            saved = self.store.read(f["env"])
            active = os.environ.get(f["env"])
            fields.append({**f, "saved": bool(saved), "hint": credentials.hint(saved) if saved else "",
                           "from_env": bool(active) and active != saved})
        return {"name": get_config().get("assistant.user_name", ""), "fields": fields,
                "first_run": not self.done_flag.exists(), "kaz_running": _daemon_running()}

    async def _get_state(self, request: web.Request) -> web.Response:
        if not self._allowed(request):
            return self._deny()
        return web.json_response(await asyncio.to_thread(self._state))

    # ---- save ----
    async def _save(self, request: web.Request) -> web.Response:
        if not self._allowed(request):
            return self._deny()
        idem = request.headers.get("Idempotency-Key", "")
        if not re.fullmatch(r"[0-9a-fA-F-]{16,64}", idem):
            return web.json_response({"error": "missing Idempotency-Key"}, status=400)
        try:
            body = await request.json()
        except Exception:
            return web.json_response({"error": "bad request"}, status=400)
        fingerprint = hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()
        async with self._lock:   # one save at a time, so a double press can't store twice
            if idem in self._idem:
                prev_hash, prev = self._idem[idem]
                if prev_hash != fingerprint:
                    return web.json_response({"error": "Idempotency-Key reused with different data"}, status=422)
                return web.json_response(prev)
            error, name, keys = _validate(body)
            if error:
                return web.json_response({"error": error}, status=400)
            result = await self._apply(name, keys)
            self._idem[idem] = (fingerprint, result)
            return web.json_response(result)

    async def _apply(self, name: str | None, keys: dict) -> dict:
        results: dict[str, dict] = {}
        new = {k: v for k, v in keys.items() if v}
        for env in [k for k, v in keys.items() if v is None]:
            await asyncio.to_thread(self.store.delete, env)
            results[env] = {"status": "removed", "saved": False}
        jobs = {k: self.checker(k, v) for k, v in new.items() if not k.startswith("SPOTIFY_")}
        spotify = [k for k in new if k.startswith("SPOTIFY_")]
        if spotify:   # the id and secret only work as a pair, so they are checked together
            cid, secret = (new.get(k) or self.store.read(k) or os.environ.get(k, "")
                           for k in ("SPOTIFY_CLIENT_ID", "SPOTIFY_CLIENT_SECRET"))
            jobs["spotify"] = self.checker("SPOTIFY_CLIENT_ID", cid, secret) if cid and secret else _unknown()
        status = dict(zip(jobs, await asyncio.gather(*jobs.values())))
        status.update({k: status["spotify"] for k in spotify})
        for env, value in new.items():
            st = status.get(env, "unreachable")
            if st != "rejected":
                await asyncio.to_thread(self.store.write, env, value)
            results[env] = {"status": st, "saved": st != "rejected"}
        name_saved = False
        if name is not None:
            await asyncio.to_thread(set_user_name, self.config_path, name)
            name_saved = True
        if name_saved or any(r["saved"] or r["status"] == "removed" for r in results.values()):
            self.done_flag.parent.mkdir(parents=True, exist_ok=True)
            self.done_flag.touch()
        log.info("setup saved: %s", {k: r["status"] for k, r in results.items()})   # statuses only, never values
        return {"results": results, "name_saved": name_saved, "kaz_running": _daemon_running()}

    # ---- finish / restart ----
    async def _done(self, request: web.Request) -> web.Response:
        if not self._allowed(request):
            return self._deny()
        self.done_flag.parent.mkdir(parents=True, exist_ok=True)
        self.done_flag.touch()
        self.finished.set()
        return web.json_response({"ok": True})

    async def _restart(self, request: web.Request) -> web.Response:
        """Restart a running KAZ so it picks up the new keys (they are read once, at start)."""
        if not self._allowed(request):
            return self._deny()
        from app.core.control import send_command, spawn_daemon, wait_for_daemon
        if _daemon_running():
            await asyncio.to_thread(send_command, "quit")
            for _ in range(50):
                if not _daemon_running():
                    break
                await asyncio.sleep(0.2)
        spawn_daemon()
        return web.json_response({"ok": await wait_for_daemon(30)})

    # ---- lifecycle ----
    async def start(self) -> str:
        app = web.Application(client_max_size=64_000)
        app.router.add_get("/", self._index)
        app.router.add_get("/api/state", self._get_state)
        app.router.add_post("/api/save", self._save)
        app.router.add_post("/api/done", self._done)
        app.router.add_post("/api/restart", self._restart)
        self._runner = web.AppRunner(app, access_log=None)
        await self._runner.setup()
        site = web.TCPSite(self._runner, "127.0.0.1", self.port)
        await site.start()
        self.port = site._server.sockets[0].getsockname()[1]
        self._last_seen = asyncio.get_running_loop().time()
        return f"http://127.0.0.1:{self.port}/#t={self.token}"

    async def stop(self) -> None:
        if self._runner:
            await self._runner.cleanup()

    async def wait(self, window: subprocess.Popen | None) -> None:
        """Until the user finishes, closes the window, or leaves it idle for IDLE_LIMIT."""
        loop = asyncio.get_running_loop()
        while not self.finished.is_set():
            if window is not None and window.poll() is not None:
                return
            if loop.time() - self._last_seen > IDLE_LIMIT:
                return
            try:
                await asyncio.wait_for(self.finished.wait(), 1.0)
            except asyncio.TimeoutError:
                pass


def _validate(body) -> tuple[str, str | None, dict]:
    """(error, name or None to leave it, {env: value | None to remove}). Empty strings mean "no change"."""
    if not isinstance(body, dict):
        return "bad request", None, {}
    name = body.get("name")
    if name is not None:
        if not isinstance(name, str) or not name.strip() or len(name.strip()) > 40 or re.search(r"[\x00-\x1f]", name):
            return "Your name should be 1 to 40 characters.", None, {}
        name = name.strip()
    keys = body.get("keys") or {}
    if not isinstance(keys, dict) or set(keys) - _ENVS:
        return "bad request", None, {}
    out = {}
    for env, value in keys.items():
        if value is None:
            out[env] = None
            continue
        if not isinstance(value, str) or len(value) > MAX_KEY:
            return "bad request", None, {}
        value = value.strip()
        if re.search(r"\s", value):
            return f"The {env} value has spaces in it; paste just the key.", None, {}
        if value:
            out[env] = value
    return "", name, out


async def _unknown() -> str:
    return "unreachable"   # half a Spotify pair: saved, checked once the other half is there


def _daemon_running() -> bool:
    from app.core.control import daemon_running
    return daemon_running()


def _edge() -> str | None:
    for base in (os.environ.get("ProgramFiles(x86)"), os.environ.get("ProgramFiles")):
        if base and Path(base, "Microsoft", "Edge", "Application", "msedge.exe").exists():
            return str(Path(base, "Microsoft", "Edge", "Application", "msedge.exe"))
    return shutil.which("msedge")


def _geometry(width: int = 560, height: int = 860) -> tuple[int, int, int, int]:
    """(x, y, w, h) centred in the screen's free area (above the taskbar), shrunk to fit small screens."""
    try:
        import ctypes
        from ctypes import wintypes
        area = wintypes.RECT()
        ctypes.windll.user32.SystemParametersInfoW(0x30, 0, ctypes.byref(area), 0)   # SPI_GETWORKAREA
        free_w, free_h = area.right - area.left, area.bottom - area.top
        w, h = min(width, free_w - 40), min(height, free_h - 40)
        return area.left + (free_w - w) // 2, area.top + (free_h - h) // 2, w, h
    except Exception:
        return 80, 40, width, 700


def open_window(url: str) -> subprocess.Popen | None:
    """An app window (no tabs or address bar) with its own profile, so it is its own process: when the user
    closes it, the process exits and the setup server stops. Falls back to the default browser."""
    edge = _edge()
    if edge:
        try:
            x, y, w, h = _geometry()
            return subprocess.Popen([edge, f"--app={url}", f"--window-size={w},{h}", f"--window-position={x},{y}", "--no-first-run",
                                     "--no-default-browser-check", f"--user-data-dir={DATA_DIR / 'setup-window'}"])
        except OSError as e:
            log.warning("setup window: %s", e)
    import webbrowser
    webbrowser.open(url)
    return None


async def run_setup() -> None:
    server = SetupServer()
    url = await server.start()
    print("KAZ setup is open in a window. If it didn't appear, open this on this PC:")
    print(f"  {url}")
    window = open_window(url)
    try:
        await server.wait(window)
    finally:
        await server.stop()
        if window is not None and window.poll() is None:
            window.terminate()
