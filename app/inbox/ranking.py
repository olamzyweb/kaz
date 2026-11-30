"""Explainable inbox ranking.

Every point comes from a named rule, and every ranked message carries the
list of rules that fired, so TMB can see why a message sits where it does.
No machine learning, no black box, just keyword and header rules.
"""
from __future__ import annotations

from .models import Message, RankedMessage

# Categories, highest priority first. The first matching category wins.
CATEGORY_RULES: list[tuple[str, tuple[str, ...]]] = [
    ("job", ("job offer", "job application", "interview", "recruiter",
             "hiring", "we would like to invite", "offer letter", "application update")),
    ("grant", ("grant", "fellowship", "funding decision", "award decision",
               "your application has been", "congratulations, you have been selected")),
    ("hackathon", ("hackathon", "registration confirmed", "you are confirmed",
                   "team confirmation", "submission received")),
    ("client", ("invoice", "contract", "proposal", "project update",
                "payment received", "client")),
    ("newsletter", ("newsletter", "unsubscribe", "weekly digest", "daily digest",
                    "view in browser")),
    ("automated", ("no-reply", "noreply", "do not reply", "automated message",
                   "notification", "alert")),
]

CATEGORY_POINTS = {
    "job": 50,
    "grant": 45,
    "hackathon": 45,
    "client": 40,
    "newsletter": -40,
    "automated": -30,
    "general": 0,
}

DIRECT_POINTS = 20
QUESTION_POINTS = 15
UNREAD_POINTS = 10

QUESTION_WORDS = (
    "could you", "can you", "please reply", "please confirm",
    "let me know", "what do you think", "are you available",
    "when are you", "?",
)

NEWSLETTER_SENDERS = ("noreply", "no-reply", "newsletter", "digest", "notifications@")


def _haystack(message: Message) -> str:
    return " ".join([message.subject, message.snippet, message.body]).lower()


def categorize(message: Message) -> str:
    text = _haystack(message)
    sender = message.sender_email.lower()
    if any(token in sender for token in NEWSLETTER_SENDERS):
        return "newsletter"
    for category, keywords in CATEGORY_RULES:
        if any(word in text for word in keywords):
            return category
    return "general"


def _is_direct(message: Message) -> bool:
    """True when the message looks addressed to TMB personally, not a list."""
    to = message.to.lower()
    if not to:
        return False
    list_markers = ("list@", "team@", "all@", "announce@", "noreply", "no-reply")
    if any(marker in to for marker in list_markers):
        return False
    return True


def score_message(message: Message) -> RankedMessage:
    category = categorize(message)
    score = CATEGORY_POINTS[category]
    reasons = [f"category {category}: {CATEGORY_POINTS[category]:+d}"]

    if category in ("newsletter", "automated"):
        score = max(0, min(100, score))
        return RankedMessage(message=message, score=score, category=category,
                             needs_reply=False, reasons=reasons)

    if _is_direct(message):
        score += DIRECT_POINTS
        reasons.append(f"addressed directly to TMB: +{DIRECT_POINTS}")

    text = _haystack(message)
    if any(word in text for word in QUESTION_WORDS):
        score += QUESTION_POINTS
        reasons.append(f"asks a question or asks for a reply: +{QUESTION_POINTS}")

    if message.unread:
        score += UNREAD_POINTS
        reasons.append(f"unread: +{UNREAD_POINTS}")

    score = max(0, min(100, score))
    needs_reply = score >= 40
    return RankedMessage(message=message, score=score, category=category,
                         needs_reply=needs_reply, reasons=reasons)


def rank_messages(messages: list[Message]) -> list[RankedMessage]:
    """Score every message and return them highest score first."""
    ranked = [score_message(m) for m in messages]
    ranked.sort(key=lambda r: (-r.score, r.message.subject.lower()))
    return ranked
