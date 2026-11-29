"""Rule-based question and coding-task detection for the Interview Copilot.

No model call: the transcript is chunked text, and a question is a sentence
that asks something or a coding task is a sentence that asks for code. The
detector is deliberately strict so statements do not become answers.
"""
from __future__ import annotations
import re
from dataclasses import dataclass
from typing import Optional

QUESTION_STARTERS = (
    "what", "why", "how", "when", "where", "who", "which", "whose", "whom",
    "can you", "could you", "would you", "will you", "do you", "did you",
    "have you", "has anyone", "is there", "are there", "tell me", "explain",
    "describe", "walk me through", "talk about",
)

CODING_VERBS = (
    "write", "fix", "explain", "implement", "refactor", "debug", "create",
    "build", "code", "solve", "optimize", "review",
)

CODING_NOUNS = (
    "function", "method", "class", "api", "endpoint", "bug", "error", "script",
    "algorithm", "query", "regex", "code", "program", "module", "test",
    "sql", "database", "loop", "array", "list", "dict",
)

CODE_LANGUAGES = {
    "python": ("python", "def ", "import ", "pip", "django", "flask"),
    "javascript": ("javascript", "js", "node", "npm", "const ", "let "),
    "typescript": ("typescript", "ts", "interface ", ": string", ": number"),
    "go": ("golang", "go ", "func "),
    "rust": ("rust", "cargo", "fn ", "let mut"),
    "java": ("java", "public class", "spring"),
    "c": ("c language", "c++", "cpp", "pointer", "malloc"),
    "sql": ("sql", "select ", "query", "postgres", "mysql"),
    "bash": ("bash", "shell", "script", "terminal"),
}


@dataclass
class Detection:
    kind: str  # question | coding | statement
    text: str
    language: Optional[str] = None
    confidence: float = 0.0


def _sentences(text: str) -> list[str]:
    parts = re.split(r"(?<=[.?!])\s+", (text or "").strip())
    return [p.strip() for p in parts if p.strip()]


def detect_language(text: str, default: Optional[str] = None) -> Optional[str]:
    lowered = " " + text.lower() + " "
    for lang, hints in CODE_LANGUAGES.items():
        if any(h in lowered for h in hints):
            return lang
    return default


def _is_coding(text: str) -> bool:
    lowered = text.lower()
    has_verb = any(v in lowered for v in CODING_VERBS)
    has_noun = any(n in lowered for n in CODING_NOUNS)
    has_fence = "```" in text
    return has_fence or (has_verb and has_noun)


def _is_question(text: str) -> bool:
    stripped = text.strip()
    if stripped.endswith("?"):
        return True
    lowered = stripped.lower()
    return any(lowered.startswith(s) for s in QUESTION_STARTERS)


def detect(text: str, code_language: Optional[str] = None) -> Detection:
    """Detect the last question or coding task in a transcript chunk.

    Returns kind statement when the chunk asks nothing, so the session stays
    quiet instead of answering small talk.
    """
    sentences = _sentences(text)
    for sentence in reversed(sentences):
        if _is_coding(sentence):
            return Detection(kind="coding", text=sentence,
                             language=detect_language(sentence, code_language),
                             confidence=0.9)
        if _is_question(sentence):
            return Detection(kind="question", text=sentence, confidence=0.9)
    joined = " ".join(sentences)
    if joined and _is_coding(joined):
        return Detection(kind="coding", text=joined,
                         language=detect_language(joined, code_language), confidence=0.6)
    if joined and _is_question(joined):
        return Detection(kind="question", text=joined, confidence=0.6)
    return Detection(kind="statement", text=joined, confidence=0.0)
