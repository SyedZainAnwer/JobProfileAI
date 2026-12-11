"""Logging setup.

Rule: never log personal data (emails, CV content) or full job descriptions.
Log identifiers, counts and error types instead.
"""

from __future__ import annotations

import logging

_FORMAT = "%(asctime)s %(levelname)s [%(name)s] %(message)s"


def configure_logging(level: str = "INFO") -> None:
    root = logging.getLogger()
    if not any(getattr(h, "_jobpilot", False) for h in root.handlers):
        handler = logging.StreamHandler()
        handler.setFormatter(logging.Formatter(_FORMAT))
        handler._jobpilot = True  # type: ignore[attr-defined]
        root.addHandler(handler)
    root.setLevel(level.upper())
    # httpx logs full URLs at INFO; keep it quieter.
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("apscheduler").setLevel(logging.WARNING)


def safe_error_message(exc: BaseException, limit: int = 300) -> str:
    """Short, single-line error description suitable for storing and showing in the UI."""
    text = f"{type(exc).__name__}: {exc}".replace("\n", " ").strip()
    return text[:limit]
