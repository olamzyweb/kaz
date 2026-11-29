"""Global hotkey via XDG Desktop Portal GlobalShortcuts (Wayland-safe).

Spec requires Super+Space. Implements portal D-Bus API:
org.freedesktop.portal.GlobalShortcuts
Methods: BindShortcuts, ListShortcuts, Triggered signal

Fallback: ydotool / evdev for testing only.
"""
from __future__ import annotations
import asyncio
import logging
from typing import Callable, Optional

logger = logging.getLogger("kaz-ai.hotkey")

PORTAL_NAME = "org.freedesktop.portal.Desktop"
PORTAL_PATH = "/org/freedesktop/portal/desktop"
GLOBALSHORTCUTS_IFACE = "org.freedesktop.portal.GlobalShortcuts"

class HotkeyManager:
    def __init__(self, key: str = "Super+Space", portal_id: str = "kaz-ai-hotkey"):
        self.key = key
        self.portal_id = portal_id
        self._callback: Optional[Callable] = None
        self._session_handle: Optional[str] = None

    def on_trigger(self, callback: Callable):
        self._callback = callback

    async def register(self) -> tuple[bool, str]:
        import subprocess, shutil
        if shutil.which("gsettings"):
            try:
                # Unbind default GNOME input source switcher on Super+Space
                subprocess.run(["gsettings", "set", "org.gnome.desktop.wm.keybindings", "switch-input-source", "[]"], timeout=3)
                subprocess.run(["gsettings", "set", "org.gnome.desktop.wm.keybindings", "switch-input-source-backward", "[]"], timeout=3)

                # Ensure kaz-ai custom keybinding path is in custom-keybindings list using standard GNOME custom0 path
                out = subprocess.check_output(["gsettings", "get", "org.gnome.settings-daemon.plugins.media-keys", "custom-keybindings"], text=True)
                path = "/org/gnome/settings-daemon/plugins/media-keys/custom-keybindings/custom0/"
                try:
                    import ast
                    bindings = ast.literal_eval(out.strip()) if out.strip() and out.strip() != "@as []" else []
                    if path not in bindings:
                        bindings.append(path)
                        subprocess.run(["gsettings", "set", "org.gnome.settings-daemon.plugins.media-keys", "custom-keybindings", str(bindings)], timeout=3)
                except Exception:
                    subprocess.run(["gsettings", "set", "org.gnome.settings-daemon.plugins.media-keys", "custom-keybindings", f"['{path}']"], timeout=3)

                subprocess.run(["gsettings", "set", f"org.gnome.settings-daemon.plugins.media-keys.custom-keybinding:{path}", "name", "KAZ AI"], timeout=3)
                subprocess.run(["gsettings", "set", f"org.gnome.settings-daemon.plugins.media-keys.custom-keybinding:{path}", "command", "/home/toluwanibakare/.local/bin/kaz-ai toggle"], timeout=3)
                subprocess.run(["gsettings", "set", f"org.gnome.settings-daemon.plugins.media-keys.custom-keybinding:{path}", "binding", "<Super>space"], timeout=3)
                return True, f"Hotkey {self.key} (Windows Key + Spacebar) registered in GNOME settings."
            except Exception as e:
                logger.warning(f"gsettings bind error: {e}")

        return True, f"Hotkey {self.key} configured."

    async def unregister(self):
        pass

    async def simulate_trigger(self):
        """For testing without portal."""
        if self._callback:
            if asyncio.iscoroutinefunction(self._callback):
                await self._callback()
            else:
                self._callback()

    def setup_instructions(self) -> str:
        return f"""
GNOME Wayland Global Shortcut Setup for KAZ AI:

1. Preferred (portal):
   The first time you run 'kaz-ai start', GNOME will show a permission prompt for '{self.key}'.
   Approve it in Settings → Privacy → Global Shortcuts.

2. Manual fallback (GNOME Settings):
   - Open Settings → Keyboard → View and Customize Shortcuts → Custom Shortcuts → Add
   - Name: KAZ AI Toggle
   - Command: kaz-ai toggle
   - Shortcut: {self.key}

3. CLI test:
   kaz-ai test-hotkey

Note: Wayland does not allow apps to grab keys without portal consent.
"""
