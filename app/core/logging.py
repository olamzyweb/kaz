"""Logging for KAZ AI."""
from __future__ import annotations
import logging
import sys
from pathlib import Path

def setup_logging(level: str = "INFO", log_file: str | None = None) -> logging.Logger:
    lvl = getattr(logging, level.upper(), logging.INFO)
    formatter = logging.Formatter(
        "%(asctime)s %(levelname)s %(name)s: %(message)s", datefmt="%H:%M:%S"
    )

    root = logging.getLogger("kaz-ai")
    root.setLevel(lvl)

    # avoid duplicate handlers
    if root.handlers:
        return root

    ch = logging.StreamHandler(sys.stdout)
    ch.setFormatter(formatter)
    root.addHandler(ch)

    if log_file:
        try:
            p = Path(log_file).expanduser()
            p.parent.mkdir(parents=True, exist_ok=True)
            fh = logging.FileHandler(p)
            fh.setFormatter(formatter)
            root.addHandler(fh)
        except Exception as e:
            root.warning(f"Could not create log file {log_file}: {e}")

    return root

def get_logger(name: str = "kaz-ai") -> logging.Logger:
    return logging.getLogger(name)
