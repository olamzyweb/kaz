import pytest
from pydantic import BaseModel
from app.tools.registry import ToolRegistry, ToolDefinition
from app.core.permissions import PermissionLevel

class Args(BaseModel):
    value: str = "x"

ran = []

async def handler(args: Args):
    ran.append(args.value)
    return True, "did it"

@pytest.fixture(autouse=True)
def _clear():
    ran.clear()

@pytest.mark.asyncio
async def test_confirmation_tool_does_not_run_by_default():
    reg = ToolRegistry()
    reg.register(ToolDefinition("send_email", "send", Args, handler, PermissionLevel.CONFIRMATION_REQUIRED))
    res = await reg.call("send_email", {"value": "a"})  # no flags: must NOT execute
    assert res["needs_confirmation"] is True
    assert ran == []

@pytest.mark.asyncio
async def test_confirmed_runs():
    reg = ToolRegistry()
    reg.register(ToolDefinition("send_email", "send", Args, handler, PermissionLevel.CONFIRMATION_REQUIRED))
    res = await reg.call("send_email", {"value": "a"}, confirmed=True)
    assert res["ok"] is True and ran == ["a"]

@pytest.mark.asyncio
async def test_precheck_blocks_before_asking():
    reg = ToolRegistry()
    reg.register(ToolDefinition("hib", "h", Args, handler, PermissionLevel.CONFIRMATION_REQUIRED, precheck=lambda a: "not supported"))
    res = await reg.call("hib", {})
    assert res["ok"] is False and res["error"] == "not supported" and "needs_confirmation" not in res
    assert ran == []

@pytest.mark.asyncio
async def test_safe_tool_unaffected():
    reg = ToolRegistry()
    reg.register(ToolDefinition("open_application", "o", Args, handler, PermissionLevel.SAFE))
    assert (await reg.call("open_application", {}))["ok"] is True

def test_hibernate_reports_unsupported_on_this_machine_shape(monkeypatch, tmp_path):
    from app.tools import power
    real = power.Path
    def fake(p):
        return {"/sys/power/state": real(tmp_path / "state"), "/sys/power/disk": real(tmp_path / "disk")}[p]
    (tmp_path / "state").write_text("freeze mem\n")
    (tmp_path / "disk").write_text("[disabled]\n")
    monkeypatch.setattr(power, "Path", fake)
    assert "Hibernate isn't set up" in power.hibernate_problem()
    (tmp_path / "state").write_text("freeze mem disk\n")
    (tmp_path / "disk").write_text("[platform] shutdown reboot\n")
    assert power.hibernate_problem() is None
