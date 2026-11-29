"""Controlled tool registry — model never executes shell directly.

Each tool has: name, description, argument schema (pydantic), permission, handler.
"""
from __future__ import annotations
import logging
from typing import Any, Dict, Callable, Optional
from pydantic import BaseModel, ValidationError
from app.core.permissions import permission_for, PermissionLevel

logger = logging.getLogger("kaz-ai.tools")

class ToolDefinition:
    def __init__(
        self,
        name: str,
        description: str,
        args_model: type[BaseModel],
        handler: Callable,
        permission: Optional[PermissionLevel] = None,
        precheck: Optional[Callable] = None,
    ):
        # precheck(validated_args) -> error string if the action can't work (checked BEFORE asking the user to confirm)
        self.precheck = precheck
        self.name = name
        self.description = description
        self.args_model = args_model
        self.handler = handler
        self.permission = permission or permission_for(name)

    def schema(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "description": self.description,
            "parameters": self.args_model.model_json_schema(),
            "permission": self.permission.value,
        }

class ToolRegistry:
    def __init__(self):
        self._tools: Dict[str, ToolDefinition] = {}

    def register(self, tool: ToolDefinition):
        self._tools[tool.name] = tool
        logger.info(f"Registered tool: {tool.name} ({tool.permission.value})")

    def get(self, name: str) -> Optional[ToolDefinition]:
        return self._tools.get(name)

    def all_schemas(self) -> list[Dict[str, Any]]:
        return [t.schema() for t in self._tools.values()]

    def all_names(self) -> list[str]:
        return list(self._tools.keys())

    async def call(self, name: str, arguments: Dict[str, Any], require_confirmation: bool = False, confirmed: bool = False) -> Dict[str, Any]:
        """Run a tool. CONFIRMATION_REQUIRED tools never run unless confirmed=True.

        `require_confirmation` is kept for old callers and ignored: confirmation is now always enforced.
        """
        tool = self.get(name)
        if not tool:
            return {"ok": False, "error": f"Unknown tool '{name}'", "permission": "blocked"}

        if tool.permission == PermissionLevel.BLOCKED:
            return {"ok": False, "error": f"Tool '{name}' is blocked.", "permission": "blocked"}

        # validate args
        try:
            validated = tool.args_model(**arguments)
        except ValidationError as e:
            return {"ok": False, "error": f"Invalid arguments for {name}: {e}", "permission": tool.permission.value}

        if tool.precheck:
            problem = tool.precheck(validated)
            if problem:
                return {"ok": False, "error": problem, "permission": tool.permission.value}

        if tool.permission == PermissionLevel.CONFIRMATION_REQUIRED and not confirmed:
            return {"ok": False, "needs_confirmation": True, "tool": name, "arguments": validated.model_dump(), "description": tool.description}

        # execute
        try:
            logger.info(f"Executing tool {name} with {validated.model_dump()}")
            import asyncio, inspect
            if inspect.iscoroutinefunction(tool.handler):
                result = await tool.handler(validated)
            else:
                result = tool.handler(validated)
                if asyncio.iscoroutine(result):
                    result = await result
            # handler may return tuple or dict
            if isinstance(result, tuple):
                ok, msg = result
                return {"ok": ok, "result": msg, "permission": tool.permission.value}
            if isinstance(result, dict):
                return {"ok": True, **result, "permission": tool.permission.value}
            return {"ok": True, "result": result, "permission": tool.permission.value}
        except Exception as e:
            logger.exception(f"Tool {name} failed")
            return {"ok": False, "error": str(e), "permission": tool.permission.value}

# global registry
registry = ToolRegistry()

def _ensure_default_tools(reg: ToolRegistry):
    if reg.get("open_application"):
        return
    try:
        from app.tools.applications import OpenApplicationArgs, CloseApplicationArgs, open_application, close_application
        from app.tools.browser import OpenUrlArgs, SearchWebArgs, SearchYouTubeArgs, open_url, search_web, search_youtube
        from app.tools.media import SetVolumeArgs, MediaControlArgs, set_volume, media_control
        from app.tools.screen import ScreenshotArgs, take_screenshot_tool
        from app.tools.clipboard import EmptyArgs, SetClipboardArgs, get_clipboard_tool, set_clipboard_tool, get_selected_text_tool
        from app.tools.tasks import CreateReminderArgs, ListRemindersArgs, CompleteReminderArgs, create_reminder, list_reminders, complete_reminder
        from app.tools.email import SendEmailArgs, send_email
        from app.tools.dictation import DictateArgs, dictate_and_type
        from app.tools.whatsapp import (SendWhatsappArgs, send_whatsapp_message, WhatsappCallArgs, whatsapp_call,
                                        WhatsappReadArgs, whatsapp_read_last_message, WhatsappSetupArgs, whatsapp_setup)
        from app.tools.calendar import AddCalendarEventArgs, GetCalendarArgs, ClearCalendarArgs, add_calendar_event, get_calendar_events, clear_calendar_events
        from app.tools.spotify import PlaySpotifyArgs, play_spotify
        from app.tools.screen import ReadScreenArgs, read_screen_tool
        from app.memory.journal import AddJournalEntryArgs, SearchJournalArgs, add_journal_entry, search_journal_entries
        from app.tools.weather import WeatherArgs, get_weather_tool
        from app.tools.calculator import CalculateArgs, calculate_tool
        from app.tools.timer_alarm import SetTimerArgs, SetAlarmArgs, set_timer_tool, set_alarm_tool
        from app.tools.windows_control import WindowControlArgs, window_control

        reg.register(ToolDefinition("open_application", "Open an application by name/alias", OpenApplicationArgs, open_application, PermissionLevel.SAFE))
        reg.register(ToolDefinition("close_application", "Close an application", CloseApplicationArgs, close_application, PermissionLevel.SAFE))
        reg.register(ToolDefinition("open_url", "Open a URL in browser", OpenUrlArgs, open_url, PermissionLevel.SAFE))
        reg.register(ToolDefinition("search_web", "Search web and open browser", SearchWebArgs, search_web, PermissionLevel.SAFE))
        reg.register(ToolDefinition("search_youtube", "Search YouTube", SearchYouTubeArgs, search_youtube, PermissionLevel.SAFE))
        reg.register(ToolDefinition("set_volume", "Set system volume", SetVolumeArgs, set_volume, PermissionLevel.SAFE))
        reg.register(ToolDefinition("media_control", "Media control play/pause/next", MediaControlArgs, media_control, PermissionLevel.SAFE))
        reg.register(ToolDefinition("take_screenshot", "Capture screen", ScreenshotArgs, take_screenshot_tool, PermissionLevel.SAFE))
        reg.register(ToolDefinition("read_screen", "Read and describe screen using multimodal AI vision", ReadScreenArgs, read_screen_tool, PermissionLevel.SAFE))
        reg.register(ToolDefinition("get_clipboard", "Read clipboard", EmptyArgs, get_clipboard_tool, PermissionLevel.SAFE))
        reg.register(ToolDefinition("set_clipboard", "Write clipboard", SetClipboardArgs, set_clipboard_tool, PermissionLevel.SAFE))
        reg.register(ToolDefinition("get_selected_text", "Get selected text", EmptyArgs, get_selected_text_tool, PermissionLevel.SAFE))
        reg.register(ToolDefinition("create_reminder", "Create reminder/task", CreateReminderArgs, create_reminder, PermissionLevel.SAFE))
        reg.register(ToolDefinition("list_reminders", "List reminders", ListRemindersArgs, list_reminders, PermissionLevel.SAFE))
        reg.register(ToolDefinition("complete_reminder", "Complete reminder", CompleteReminderArgs, complete_reminder, PermissionLevel.SAFE))
        reg.register(ToolDefinition("set_timer", "Set a timer for minutes or seconds", SetTimerArgs, set_timer_tool, PermissionLevel.SAFE))
        reg.register(ToolDefinition("set_alarm", "Set an alarm for a specific time", SetAlarmArgs, set_alarm_tool, PermissionLevel.SAFE))
        reg.register(ToolDefinition("send_email", "Send email (needs confirm)", SendEmailArgs, send_email, PermissionLevel.CONFIRMATION_REQUIRED))
        reg.register(ToolDefinition("dictate_and_type", "Listen to voice and paste/type into active text box", DictateArgs, dictate_and_type, PermissionLevel.SAFE))
        reg.register(ToolDefinition("send_whatsapp_message", "Send a WhatsApp message to a contact (by name or number)", SendWhatsappArgs, send_whatsapp_message, PermissionLevel.CONFIRMATION_REQUIRED))
        reg.register(ToolDefinition("whatsapp_call", "Start a WhatsApp audio or video call with a contact", WhatsappCallArgs, whatsapp_call, PermissionLevel.CONFIRMATION_REQUIRED))
        reg.register(ToolDefinition("whatsapp_read_last_message", "Read the most recent message a WhatsApp contact sent", WhatsappReadArgs, whatsapp_read_last_message, PermissionLevel.SAFE))
        reg.register(ToolDefinition("window_control", "Close, minimize, maximize, or restore the currently focused window", WindowControlArgs, window_control, PermissionLevel.SAFE))
        reg.register(ToolDefinition("whatsapp_setup", "Open the dedicated KAZ WhatsApp window and check whether it is linked/logged in", WhatsappSetupArgs, whatsapp_setup, PermissionLevel.SAFE))
        reg.register(ToolDefinition("add_calendar_event", "Add event/meeting/reminder to calendar", AddCalendarEventArgs, add_calendar_event, PermissionLevel.SAFE))
        reg.register(ToolDefinition("get_calendar_events", "Fetch calendar schedule and upcoming meetings for TMB", GetCalendarArgs, get_calendar_events, PermissionLevel.SAFE))
        reg.register(ToolDefinition("clear_calendar_events", "Clear scheduled events from calendar for today or all", ClearCalendarArgs, clear_calendar_events, PermissionLevel.SAFE))
        reg.register(ToolDefinition("play_spotify", "Play a song, artist, album, or playlist on Spotify", PlaySpotifyArgs, play_spotify, PermissionLevel.SAFE))
        reg.register(ToolDefinition("add_journal_entry", "Record note/journal entry of plans or thoughts discussed", AddJournalEntryArgs, add_journal_entry, PermissionLevel.SAFE))
        reg.register(ToolDefinition("search_journal", "Search notes and journal entries by keyword or date", SearchJournalArgs, search_journal_entries, PermissionLevel.SAFE))
        reg.register(ToolDefinition("get_weather", "Fetch current weather forecast for location or current area", WeatherArgs, get_weather_tool, PermissionLevel.SAFE))
        reg.register(ToolDefinition("calculate", "Perform math calculations, unit and temperature conversions", CalculateArgs, calculate_tool, PermissionLevel.SAFE))
    except Exception as e:
        logger.warning(f"Error auto-registering default tools: {e}")

def get_registry() -> ToolRegistry:
    _ensure_default_tools(registry)
    return registry
