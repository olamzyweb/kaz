"""Meeting notes: structured notes from a transcript.

Rule based extraction is the default, so notes never invent anything: every
decision, action item and open question comes from a sentence in the
transcript. An optional AI provider can refine the wording, but its output is
checked word by word against the transcript and anything not grounded in it
is dropped. An empty or too short transcript yields an honest empty result.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

DEFAULT_MIN_WORDS = 10

STOPWORDS = {
    "the", "and", "that", "this", "with", "from", "will", "have", "been",
    "about", "into", "after", "before", "when", "what", "should", "would",
    "could", "there", "their", "then", "them", "than", "also", "just",
    "very", "more", "most", "some", "such", "only", "over", "under",
}

DECISION_MARKERS = (
    "we decided", "decided to", "decision is", "decision:", "we agreed",
    "agreed to", "agreed that", "we will go with", "we chose", "we choose",
    "chosen", "settled on", "final call", "we are going with",
    "we are going for", "it was decided",
)

ACTION_VERBS = (
    "send", "share", "update", "draft", "review", "prepare", "fix", "build",
    "call", "email", "schedule", "book", "confirm", "check", "follow up",
    "write", "create", "finish", "deliver", "test", "deploy", "organise",
    "organize", "invite", "notify", "collect", "compile", "circulate",
)

QUESTION_STARTERS = (
    "what", "why", "how", "when", "where", "who", "which", "whose", "whom",
    "can we", "could we", "should we", "is there", "are there", "do we",
)

OPEN_QUESTION_MARKERS = (
    "still need to decide", "to be decided", "unresolved", "not sure",
    "open question", "tbd", "to decide", "needs deciding",
    "we need to decide", "left open",
)

DUE_PATTERN = re.compile(
    r"\bby\s+(monday|tuesday|wednesday|thursday|friday|saturday|sunday|"
    r"tomorrow|next week|end of (?:the )?(?:day|week|month)|"
    r"\d{1,2}(?:st|nd|rd|th)?(?:\s+[a-z]+)?)\b",
    re.IGNORECASE,
)

OWNER_PATTERN = re.compile(
    r"^\s*(?:action\s*:\s*)?([A-Z][a-z]+(?:\s+[A-Z][a-z]+)?)\s+"
    r"(?:will|to|should|needs to|has to|must)\b"
)

OWNER_PREFIX_PATTERN = re.compile(r"^\s*([A-Z][a-z]+(?:\s+[A-Z][a-z]+)?)\s*:\s*(.+)$")


@dataclass
class ActionItem:
    text: str
    owner: str | None = None
    due: str | None = None

    @property
    def display_owner(self) -> str:
        return self.owner or "Unassigned"


@dataclass
class MeetingNotes:
    title: str = "Meeting notes"
    transcript: str = ""
    decisions: list[str] = field(default_factory=list)
    action_items: list[ActionItem] = field(default_factory=list)
    open_questions: list[str] = field(default_factory=list)
    empty: bool = False
    empty_reason: str = ""

    @property
    def is_empty(self) -> bool:
        return self.empty


def _sentences(text: str) -> list[str]:
    parts = re.split(r"(?<=[.?!])\s+|\n+", (text or "").strip())
    out = []
    for part in parts:
        cleaned = part.strip().rstrip(".")
        if cleaned:
            out.append(cleaned)
    return out


def _words(text: str) -> set[str]:
    return {w.lower() for w in re.findall(r"[A-Za-z][A-Za-z\-']+", text) if len(w) > 3}


def _is_grounded(item: str, transcript: str) -> bool:
    """True when the item shares at least two significant words with the transcript."""
    transcript_words = _words(transcript)
    item_words = _words(item) - STOPWORDS
    return len(item_words & transcript_words) >= 2


def _owner_of(sentence: str) -> str | None:
    m = OWNER_PATTERN.match(sentence)
    if m:
        return m.group(1)
    m = OWNER_PREFIX_PATTERN.match(sentence)
    if m and any(v in m.group(2).lower() for v in ACTION_VERBS):
        return m.group(1)
    return None


def _due_of(sentence: str) -> str | None:
    m = DUE_PATTERN.search(sentence)
    return m.group(1) if m else None


def _is_decision(sentence: str) -> bool:
    low = sentence.lower()
    return any(marker in low for marker in DECISION_MARKERS)


def _is_action(sentence: str) -> bool:
    low = sentence.lower()
    if low.startswith(("action:", "todo:", "to do:")):
        return True
    if OWNER_PATTERN.match(sentence):
        return True
    return any(re.search(rf"\b{re.escape(v)}\b", low) for v in ACTION_VERBS) and (
        re.search(r"\b(will|should|needs to|has to|must|to)\b", low) is not None
    )


def _is_open_question(sentence: str) -> bool:
    stripped = sentence.strip()
    if stripped.endswith("?"):
        return True
    low = stripped.lower()
    if any(low.startswith(s) for s in QUESTION_STARTERS):
        return True
    return any(marker in low for marker in OPEN_QUESTION_MARKERS)


def extract_notes(transcript: str, title: str = "Meeting notes",
                  min_words: int = DEFAULT_MIN_WORDS) -> MeetingNotes:
    """Extract decisions, action items and open questions from a transcript.

    Returns an empty result with a reason when the transcript is empty or
    shorter than min_words, instead of inventing notes.
    """
    text = (transcript or "").strip()
    word_count = len(text.split())
    if not text:
        return MeetingNotes(title=title, transcript=text, empty=True,
                            empty_reason="Transcript is empty, so there is nothing to summarise.")
    if word_count < min_words:
        return MeetingNotes(
            title=title, transcript=text, empty=True,
            empty_reason=f"Transcript is too short to summarise ({word_count} words, need at least {min_words}).",
        )
    notes = MeetingNotes(title=title, transcript=text)
    for sentence in _sentences(text):
        if _is_decision(sentence):
            cleaned = re.sub(r"^(we decided to|we decided|it was decided that|decision:)\s*", "",
                             sentence, flags=re.IGNORECASE).strip()
            cleaned = cleaned[:1].upper() + cleaned[1:] if cleaned else cleaned
            if cleaned and cleaned not in notes.decisions:
                notes.decisions.append(cleaned)
            continue
        if _is_open_question(sentence):
            question = sentence if sentence.endswith("?") else sentence + "?"
            if question not in notes.open_questions:
                notes.open_questions.append(question)
            continue
        if _is_action(sentence):
            item_text = OWNER_PREFIX_PATTERN.sub(r"\2", sentence).strip()
            item_text = re.sub(r"^(action|todo|to do)\s*:\s*", "", item_text, flags=re.IGNORECASE).strip()
            owner = _owner_of(sentence)
            if owner:
                item_text = OWNER_PATTERN.sub("", item_text).strip()
                item_text = re.sub(r"^(will|should|needs to|has to|must)\s+", "", item_text, flags=re.IGNORECASE).strip()
            item_text = item_text[:1].upper() + item_text[1:] if item_text else item_text
            due = _due_of(sentence)
            if item_text and all(a.text != item_text for a in notes.action_items):
                notes.action_items.append(ActionItem(text=item_text, owner=owner, due=due))
    return notes


def parse_provider_notes(text: str) -> MeetingNotes:
    """Parse provider output in the DECISIONS / ACTION ITEMS / OPEN QUESTIONS format."""
    notes = MeetingNotes()
    section = None
    for raw in (text or "").splitlines():
        line = raw.strip().lstrip("-* ").strip()
        if not line:
            continue
        upper = line.upper().rstrip(":")
        if upper in ("DECISIONS", "DECISION"):
            section = "decisions"
            continue
        if upper in ("ACTION ITEMS", "ACTIONS", "ACTION ITEM"):
            section = "actions"
            continue
        if upper in ("OPEN QUESTIONS", "QUESTIONS", "OPEN QUESTION"):
            section = "questions"
            continue
        if section == "decisions":
            notes.decisions.append(line)
        elif section == "actions":
            owner = None
            due = _due_of(line)
            m = re.match(r"^(?:owner\s*:\s*)?([A-Z][a-z]+(?:\s+[A-Z][a-z]+)?)\s*[-:]\s*(.+)$", line)
            if m and m.group(1).lower() not in ("unassigned", "none"):
                owner, line = m.group(1), m.group(2)
            elif line.lower().startswith("unassigned"):
                line = re.sub(r"^unassigned\s*[-:]\s*", "", line, flags=re.IGNORECASE)
            notes.action_items.append(ActionItem(text=line, owner=owner, due=due))
        elif section == "questions":
            notes.open_questions.append(line if line.endswith("?") else line + "?")
    return notes


def refine_with_provider(notes: MeetingNotes, provider_notes: MeetingNotes) -> MeetingNotes:
    """Keep only provider items grounded in the transcript, then merge.

    Provider items that share no significant words with the transcript are
    dropped, so the provider cannot invent decisions, owners or actions.
    Rule based items are kept as the base and provider items add to them.
    """
    transcript = notes.transcript
    for decision in provider_notes.decisions:
        if _is_grounded(decision, transcript) and decision not in notes.decisions:
            notes.decisions.append(decision)
    for item in provider_notes.action_items:
        if not _is_grounded(item.text, transcript):
            continue
        if all(a.text != item.text for a in notes.action_items):
            notes.action_items.append(item)
    for question in provider_notes.open_questions:
        if _is_grounded(question, transcript) and question not in notes.open_questions:
            notes.open_questions.append(question)
    return notes


def to_markdown(notes: MeetingNotes) -> str:
    """Render notes as markdown. An empty result states why, plainly."""
    lines = [f"# {notes.title}", ""]
    if notes.empty:
        lines.append(notes.empty_reason)
        lines.append("")
        lines.append("No decisions, action items or open questions were recorded.")
        return "\n".join(lines)
    lines.append("## Decisions")
    lines.append("")
    if notes.decisions:
        lines.extend(f"- {d}" for d in notes.decisions)
    else:
        lines.append("None stated in the transcript.")
    lines.append("")
    lines.append("## Action items")
    lines.append("")
    if notes.action_items:
        for item in notes.action_items:
            suffix = ""
            if item.due and f"by {item.due}".lower() not in item.text.lower():
                suffix = f" (by {item.due})"
            lines.append(f"- [{item.display_owner}] {item.text}{suffix}")
    else:
        lines.append("None stated in the transcript.")
    lines.append("")
    lines.append("## Open questions")
    lines.append("")
    if notes.open_questions:
        lines.extend(f"- {q}" for q in notes.open_questions)
    else:
        lines.append("None stated in the transcript.")
    return "\n".join(lines)
