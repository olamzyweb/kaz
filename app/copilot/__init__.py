"""Interview Copilot: live answers from computer audio, clean-room rebuild of the
Autopilot feature set for KAZ. Feature-first folder, one clear job per file."""
from __future__ import annotations
from app.copilot.answer import CopilotAnswerer, MockProvider, build_prompt
from app.copilot.area_select import AreaSelector, SelectionState, select_area
from app.copilot.capture import MonitorCapture, MonitorInfo, check_capture_available, default_monitor, list_monitors
from app.copilot.cv import CVData, CVStore, parse_cv, read_cv
from app.copilot.detect import Detection, detect, detect_language
from app.copilot.overlay import CopilotOverlay
from app.copilot.screen import ScreenAssist, capture_area, capture_screenshot, needs_screen
from app.copilot.session import CopilotSession
from app.copilot.stealth import HideHotkey, StealthWatcher, capture_active
from app.copilot.store import CopilotStore
from app.copilot.transcriber import CopilotTranscriber

__all__ = [
    "CopilotAnswerer", "MockProvider", "build_prompt",
    "AreaSelector", "SelectionState", "select_area",
    "MonitorCapture", "MonitorInfo", "check_capture_available", "default_monitor", "list_monitors",
    "CVData", "CVStore", "parse_cv", "read_cv",
    "Detection", "detect", "detect_language",
    "CopilotOverlay",
    "ScreenAssist", "capture_area", "capture_screenshot", "needs_screen",
    "CopilotSession",
    "HideHotkey", "StealthWatcher", "capture_active",
    "CopilotStore", "CopilotTranscriber",
]
