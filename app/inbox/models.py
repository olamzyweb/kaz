"""Inbox message and draft models for KAZ inbox triage.

Plain dataclasses only. No Gmail calls and no sending live here.
"""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Message:
    """One inbox message, as returned by a provider."""

    id: str
    sender: str = ""
    sender_email: str = ""
    to: str = ""
    subject: str = ""
    snippet: str = ""
    body: str = ""
    date: str = ""
    unread: bool = True
    labels: list[str] = field(default_factory=list)


@dataclass
class RankedMessage:
    """A message with its explainable triage score."""

    message: Message
    score: int
    category: str
    needs_reply: bool
    reasons: list[str] = field(default_factory=list)


@dataclass
class Draft:
    """A reply draft. Drafts only, never sent by this feature."""

    id: int | None = None
    message_id: str = ""
    to: str = ""
    subject: str = ""
    body: str = ""
    compose_url: str = ""
    status: str = "draft"


@dataclass
class TriageSummary:
    """What one triage run found, ranked highest first."""

    ranked: list[RankedMessage] = field(default_factory=list)
    drafts: list[Draft] = field(default_factory=list)
    surfaced_new: int = 0
    skipped_already_surfaced: int = 0
    total_seen: int = 0
    source: str = ""
    note: str = ""
