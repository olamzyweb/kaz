import pytest
from pydantic import BaseModel
from app.tools.registry import ToolRegistry, ToolDefinition
from app.core.permissions import PermissionLevel

class Args(BaseModel):
    value: str

async def handler(args: Args):
    return True, f"got {args.value}"

@pytest.mark.asyncio
async def test_register_and_call():
    reg = ToolRegistry()
    reg.register(ToolDefinition("test_tool", "test", Args, handler, PermissionLevel.SAFE))
    assert reg.get("test_tool") is not None
    res = await reg.call("test_tool", {"value": "hello"})
    assert res["ok"] is True
    assert "hello" in res["result"]

@pytest.mark.asyncio
async def test_unknown_tool():
    reg = ToolRegistry()
    res = await reg.call("nope", {})
    assert res["ok"] is False

@pytest.mark.asyncio
async def test_validation_error():
    reg = ToolRegistry()
    reg.register(ToolDefinition("test_tool", "test", Args, handler, PermissionLevel.SAFE))
    res = await reg.call("test_tool", {})  # missing value
    assert res["ok"] is False
    assert "Invalid arguments" in res["error"]

@pytest.mark.asyncio
async def test_confirmation_required_flag():
    reg = ToolRegistry()
    reg.register(ToolDefinition("send_email", "send", Args, handler, PermissionLevel.CONFIRMATION_REQUIRED))
    res = await reg.call("send_email", {"value": "x"}, require_confirmation=True)
    assert res.get("needs_confirmation") is True
