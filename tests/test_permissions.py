from app.core.permissions import permission_for, is_blocked_command, PermissionLevel

def test_safe():
    assert permission_for("open_application") == PermissionLevel.SAFE
    assert permission_for("set_volume") == PermissionLevel.SAFE

def test_confirmation():
    assert permission_for("send_email") == PermissionLevel.CONFIRMATION_REQUIRED
    assert permission_for("delete_file") == PermissionLevel.CONFIRMATION_REQUIRED
    assert permission_for("unknown_tool") == PermissionLevel.CONFIRMATION_REQUIRED

def test_blocked_patterns():
    assert is_blocked_command("rm -rf /")
    assert is_blocked_command("sudo rm -rf /tmp")
    assert not is_blocked_command("ls -la")

def test_blocked_tool_still_confirmation():
    # unknown defaults to confirmation, not blocked level (blocked is for shell patterns)
    assert permission_for("run_shell") == PermissionLevel.CONFIRMATION_REQUIRED
