"""Power and health management for KAZ AI — posture reminders and idle auto-suspend."""
from __future__ import annotations

import asyncio
import shutil
import subprocess

def get_idle_time_seconds() -> int:
    """Gets current system idle time in seconds on Linux/GNOME."""
    # Try xprintidle if installed
    if shutil.which("xprintidle"):
        try:
            out = subprocess.check_output(["xprintidle"], text=True).strip()
            return int(out) // 1000
        except Exception:
            pass

    # Try GNOME Mutter IdleMonitor via gdbus
    try:
        out = subprocess.check_output([
            "gdbus", "call", "--session",
            "--dest", "org.gnome.Mutter.IdleMonitor",
            "--object-path", "/org/gnome/Mutter/IdleMonitor/Core",
            "--method", "org.gnome.Mutter.IdleMonitor.GetIdletime"
        ], text=True, timeout=3)
        # Output format: (uint64 123456,) in milliseconds
        import re
        m = re.search(r"(\d+)", out)
        if m:
            return int(m.group(1)) // 1000
    except Exception:
        pass

    return 0

def suspend_system() -> tuple[bool, str]:
    """Suspends the system (sleep/hibernate)."""
    try:
        if shutil.which("systemctl"):
            subprocess.run(["systemctl", "suspend"], check=False)
            return True, "System suspended."
        # Try GNOME SessionManager
        subprocess.run([
            "gdbus", "call", "--session",
            "--dest", "org.gnome.SessionManager",
            "--object-path", "/org/gnome/SessionManager",
            "--method", "org.gnome.SessionManager.Suspend"
        ], check=False)
        return True, "System suspended."
    except Exception as e:
        return False, f"Failed to suspend system: {e}"

class PowerHealthManager:
    def __init__(self, posture_interval_mins: int = 45, idle_suspend_mins: int = 30):
        self.posture_interval_mins = posture_interval_mins
        self.idle_suspend_mins = idle_suspend_mins
        self._running = False
        self._task: asyncio.Task | None = None

    async def start(self, tts=None, overlay=None):
        """Starts background monitoring loop."""
        self._running = True
        self._task = asyncio.create_task(self._monitor_loop(tts, overlay))

    async def stop(self):
        self._running = False
        if self._task:
            self._task.cancel()

    async def _monitor_loop(self, tts, overlay):
        active_minutes = 0
        while self._running:
            await asyncio.sleep(60)
            idle_sec = get_idle_time_seconds()

            # Auto-suspend check if idle > threshold
            if idle_sec >= self.idle_suspend_mins * 60:
                print(f"[PowerHealth] System idle for {idle_sec // 60} minutes. Suspending system...")
                suspend_system()
                await asyncio.sleep(300)
                continue

            # Active usage posture reminder check
            if idle_sec < 120:  # User actively using system
                active_minutes += 1
                if active_minutes >= self.posture_interval_mins:
                    active_minutes = 0
                    msg = "Boss, you have been working for 45 minutes. Take a quick moment to stretch and stand up."
                    print(f"KAZ [Health Reminder]: {msg}")
                    if overlay:
                        overlay.update("Reminder", msg)
                    if tts:
                        from app.audio.sounds import play_sound
                        await play_sound("alert")
                        await tts.speak(msg)
            else:
                active_minutes = 0
