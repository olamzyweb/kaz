"""Permission system for tool execution.

SAFE: auto-execute
CONFIRMATION_REQUIRED: needs user confirm
BLOCKED: never auto-execute without explicit dev config
"""
from __future__ import annotations
from enum import Enum

class PermissionLevel(str, Enum):
    SAFE = "safe"
    CONFIRMATION_REQUIRED = "confirmation_required"
    BLOCKED = "blocked"

# Default registry — tools can override per-tool
SAFE_TOOLS = {
    "open_application",
    "open_url",
    "search_web",
    "take_screenshot",
    "get_clipboard",
    "get_selected_text",
    "set_clipboard",
    "set_volume",
    "media_control",
    "list_files",
    "search_files",
    "open_file",
    "get_current_url",
    "get_page_title",
}

CONFIRMATION_TOOLS = {
    "send_email",
    "create_file",
    "delete_file",
    "move_file",
    "copy_file",
    "rename_file",
    "create_reminder",
    "run_shell",
    "install_package",
}

BLOCKED_PATTERNS = [
    "rm -rf",
    "mkfs",
    "dd if=",
    "sudo rm",
    ":(){:|:&};:",
]

def permission_for(tool_name: str) -> PermissionLevel:
    if tool_name in SAFE_TOOLS:
        return PermissionLevel.SAFE
    if tool_name in CONFIRMATION_TOOLS:
        return PermissionLevel.CONFIRMATION_REQUIRED
    # unknown tools default to confirmation
    return PermissionLevel.CONFIRMATION_REQUIRED

def is_blocked_command(cmd: str) -> bool:
    low = cmd.lower()
    return any(p in low for p in BLOCKED_PATTERNS)
