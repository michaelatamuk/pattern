"""Logging: application logs separate from the agent trace, secrets redacted."""

from __future__ import annotations

import logging
import re
from pathlib import Path

_SECRET = re.compile(r"(sk-[A-Za-z0-9_-]{8,}|Bearer\s+[A-Za-z0-9._-]+)")


class RedactingFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.msg, str):
            record.msg = _SECRET.sub("[redacted]", record.msg)
        return True


def configure(level: str = "INFO", log_dir: Path | None = None) -> None:
    root = logging.getLogger("pattern")
    root.setLevel(getattr(logging, level.upper(), logging.INFO))
    root.handlers.clear()
    formatter = logging.Formatter("%(asctime)s %(levelname)s %(name)s %(message)s")
    console = logging.StreamHandler()
    console.setFormatter(formatter)
    console.addFilter(RedactingFilter())
    root.addHandler(console)
    if log_dir is not None:
        log_dir.mkdir(parents=True, exist_ok=True)
        file_handler = logging.FileHandler(log_dir / "pattern.log", encoding="utf-8")
        file_handler.setFormatter(formatter)
        file_handler.addFilter(RedactingFilter())
        root.addHandler(file_handler)
    root.propagate = False


def get(name: str) -> logging.Logger:
    return logging.getLogger(f"pattern.{name}")
