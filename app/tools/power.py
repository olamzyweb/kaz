"""Power tools — suspend and hibernate (both need confirmation; hibernate is capability-checked first)."""
from __future__ import annotations
import subprocess
from pathlib import Path
from pydantic import BaseModel

class EmptyArgs(BaseModel):
    pass

def hibernate_problem() -> str | None:
    """Return why hibernate can't work on this machine, or None if it can."""
    try:
        states = Path("/sys/power/state").read_text().split()
        disk = Path("/sys/power/disk").read_text()
    except OSError:
        return "I can't read this machine's power capabilities."
    if "disk" not in states or "[disabled]" in disk:
        return ("Hibernate isn't set up on this PC. It has no disk swap for the memory image, only compressed RAM swap. "
                "I can suspend instead if you like.")
    return None

def _hibernate_precheck(_args) -> str | None:
    return hibernate_problem()

def _delayed(cmd: str) -> None:
    # Delay so the spoken reply finishes before the machine sleeps.
    subprocess.Popen(["sh", "-c", f"sleep 4; {cmd}"], start_new_session=True,
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

async def suspend_system(_args: EmptyArgs):
    _delayed("systemctl suspend")
    return True, "Suspending in a few seconds. See you in a bit, Boss."

async def hibernate_system(_args: EmptyArgs):
    problem = hibernate_problem()
    if problem:
        return False, problem
    _delayed("systemctl hibernate")
    return True, "Hibernating in a few seconds."

POWER_PRECHECKS = {"hibernate_system": _hibernate_precheck}
