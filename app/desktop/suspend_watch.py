"""Watches logind for a real system suspend, so KAZ stops cleanly the instant sleep begins instead of
picking back up mid-sentence/mid-task the moment the lid reopens (a true suspend freezes every process, so
whatever audio/response was in flight when it hit resumes exactly where it was paused on wake)."""
from __future__ import annotations
import asyncio
import logging

log = logging.getLogger("kaz-ai.suspend")

async def watch_suspend(on_sleep, on_wake=None):
    """Runs forever. Calls on_sleep() the moment logind's PrepareForSleep(true) signal fires, and on_wake() (if
    given) on PrepareForSleep(false). Best-effort: if gdbus/logind isn't reachable, this just never fires."""
    while True:
        proc = None
        try:
            proc = await asyncio.create_subprocess_exec(
                "gdbus", "monitor", "--system", "--dest", "org.freedesktop.login1",
                "--object-path", "/org/freedesktop/login1",
                stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL,
            )
            assert proc.stdout
            while True:
                line = await proc.stdout.readline()
                if not line:
                    break
                text = line.decode(errors="ignore")
                if "PrepareForSleep" not in text:
                    continue
                if "(true,)" in text or "(true)" in text:
                    try:
                        await on_sleep()
                    except Exception:
                        log.exception("suspend on_sleep handler failed")
                elif ("(false,)" in text or "(false)" in text) and on_wake:
                    try:
                        await on_wake()
                    except Exception:
                        log.exception("suspend on_wake handler failed")
        except FileNotFoundError:
            return  # no gdbus on this system: nothing we can do
        except Exception:
            log.exception("suspend watcher crashed, restarting in 5s")
        finally:
            if proc and proc.returncode is None:
                try:
                    proc.kill()
                except Exception:
                    pass
        await asyncio.sleep(5)
