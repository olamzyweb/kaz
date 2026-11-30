"""Inbox triage and reply drafts for KAZ.

Run each morning: rank the inbox by what needs an answer, draft replies in
TMB's voice, save the drafts for his approval. Drafts only, nothing is sent.

Imports are lazy (PEP 562) so that `python -m app.inbox.triage` does not
trigger a duplicate module import warning.
"""
from __future__ import annotations

import importlib

_EXPORTS = {
    "DEFAULT_SETTINGS": ("app.inbox.triage", "DEFAULT_SETTINGS"),
    "Draft": ("app.inbox.models", "Draft"),
    "GmailNotConfigured": ("app.inbox.gmail", "GmailNotConfigured"),
    "GmailProvider": ("app.inbox.gmail", "GmailProvider"),
    "InboxStore": ("app.inbox.store", "InboxStore"),
    "Message": ("app.inbox.models", "Message"),
    "RankedMessage": ("app.inbox.models", "RankedMessage"),
    "TriageSummary": ("app.inbox.models", "TriageSummary"),
    "categorize": ("app.inbox.ranking", "categorize"),
    "draft_reply": ("app.inbox.drafts", "draft_reply"),
    "format_summary": ("app.inbox.triage", "format_summary"),
    "load_settings": ("app.inbox.triage", "load_settings"),
    "morning_triage": ("app.inbox.triage", "morning_triage"),
    "rank_messages": ("app.inbox.ranking", "rank_messages"),
    "score_message": ("app.inbox.ranking", "score_message"),
    "triage_inbox": ("app.inbox.triage", "triage_inbox"),
}

__all__ = sorted(_EXPORTS)


def __getattr__(name: str):
    if name in _EXPORTS:
        module_name, attr = _EXPORTS[name]
        return getattr(importlib.import_module(module_name), attr)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
