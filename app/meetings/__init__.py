"""Meeting notes to action items.

Importing this package stays light on purpose: it only exposes the
extraction helpers. The pipeline (app.meetings.notes) is imported
directly, so `python -m app.meetings.notes` runs without a reimport warning.
"""
from app.meetings.extract import ActionItem, MeetingNotes, extract_notes, to_markdown

__all__ = ["ActionItem", "MeetingNotes", "extract_notes", "to_markdown"]
