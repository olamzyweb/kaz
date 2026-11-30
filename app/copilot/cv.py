"""CV parsing for the Interview Copilot.

Reads a CV from PDF (pdftotext), DOCX (stdlib zipfile plus XML), or plain
text, and hands the text to the answerer as grounding. Answers come only from
what the CV says; when it does not cover the question the answerer says so.
No new dependencies: DOCX is a zip of XML, PDF uses the poppler tool.
"""
from __future__ import annotations
import re
import shutil
import subprocess
import zipfile
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

MAX_CONTEXT_CHARS = 4000


def _read_pdf(path: Path) -> str:
    if shutil.which("pdftotext"):
        try:
            out = subprocess.check_output(["pdftotext", "-layout", str(path), "-"],
                                          text=True, timeout=30)
            return out
        except Exception:
            pass
    # Fallback without poppler: pull printable text runs from the raw bytes.
    try:
        raw = path.read_bytes()
    except OSError:
        return ""
    runs = re.findall(rb"[\x20-\x7e]{8,}", raw)
    return "\n".join(r.decode("ascii", errors="ignore") for r in runs)


def _read_docx(path: Path) -> str:
    try:
        with zipfile.ZipFile(path) as zf:
            xml = zf.read("word/document.xml")
    except Exception:
        return ""
    try:
        root = ET.fromstring(xml)
    except ET.ParseError:
        return ""
    ns = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
    parts = []
    for para in root.findall(".//w:p", ns):
        text = "".join(t.text or "" for t in para.findall(".//w:t", ns))
        if text.strip():
            parts.append(text.strip())
    return "\n".join(parts)


def read_cv(path: str | Path) -> str:
    """Extract plain text from a CV file. Empty string when it cannot be read."""
    p = Path(path)
    if not p.exists():
        return ""
    suffix = p.suffix.lower()
    if suffix == ".pdf":
        return _read_pdf(p)
    if suffix == ".docx":
        return _read_docx(p)
    try:
        return p.read_text(errors="ignore")
    except OSError:
        return ""


@dataclass
class CVData:
    path: str
    text: str = ""
    lines: list[str] = field(default_factory=list)

    @property
    def loaded(self) -> bool:
        return bool(self.text.strip())

    def context(self, max_chars: int = MAX_CONTEXT_CHARS) -> str:
        """CV text for the answer prompt, truncated to a sane size."""
        return self.text.strip()[:max_chars]


def parse_cv(path: str | Path) -> CVData:
    text = read_cv(path)
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    return CVData(path=str(path), text=text, lines=lines)


class CVStore:
    def __init__(self):
        self.data: Optional[CVData] = None

    @property
    def loaded(self) -> bool:
        return self.data is not None and self.data.loaded

    def load(self, path: str | Path) -> CVData:
        self.data = parse_cv(path)
        return self.data

    def clear(self) -> None:
        self.data = None

    def context(self) -> str:
        return self.data.context() if self.data else ""
