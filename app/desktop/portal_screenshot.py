"""Wayland-safe screenshot through the XDG Desktop Portal (org.freedesktop.portal.Screenshot).

Runs as a tiny helper process (`python -m app.desktop.portal_screenshot`) so its GLib main loop never touches the
daemon's asyncio loop. Prints one JSON line: {"ok": true, "path": "..."} or {"ok": false, "error": "..."}.
"""
from __future__ import annotations
import json
import sys
import time
from urllib.parse import unquote

def capture(timeout_s: int = 20) -> dict:
    try:
        import gi
        gi.require_version("Gio", "2.0")
        from gi.repository import Gio, GLib
    except Exception as e:  # PyGObject missing
        return {"ok": False, "error": f"PyGObject unavailable: {e}"}

    bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
    sender = bus.get_unique_name().lstrip(":").replace(".", "_")
    token = f"kaz{int(time.time() * 1000)}"
    req_path = f"/org/freedesktop/portal/desktop/request/{sender}/{token}"
    result: dict = {}
    loop = GLib.MainLoop()

    def on_response(_c, _s, _p, _i, _sig, params):
        code, res = params.unpack()
        result["code"], result["res"] = code, res
        loop.quit()

    sub = bus.signal_subscribe("org.freedesktop.portal.Desktop", "org.freedesktop.portal.Request", "Response",
                               req_path, None, Gio.DBusSignalFlags.NONE, on_response)
    try:
        bus.call_sync(
            "org.freedesktop.portal.Desktop", "/org/freedesktop/portal/desktop",
            "org.freedesktop.portal.Screenshot", "Screenshot",
            GLib.Variant("(sa{sv})", ("", {"handle_token": GLib.Variant("s", token),
                                           "interactive": GLib.Variant("b", False)})),
            None, Gio.DBusCallFlags.NONE, 5000, None)
    except Exception as e:
        bus.signal_unsubscribe(sub)
        return {"ok": False, "error": f"portal call failed: {e}"}
    GLib.timeout_add_seconds(timeout_s, loop.quit)
    loop.run()
    bus.signal_unsubscribe(sub)

    if result.get("code") != 0:
        return {"ok": False, "error": "Screenshot was cancelled or denied by the desktop."}
    uri = (result.get("res") or {}).get("uri")
    if not uri:
        return {"ok": False, "error": "Portal returned no image."}
    return {"ok": True, "path": unquote(uri.replace("file://", "", 1))}

if __name__ == "__main__":
    print(json.dumps(capture()))
    sys.exit(0)
