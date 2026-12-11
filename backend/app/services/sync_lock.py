"""Mutual exclusion for collection runs.

PostgreSQL: a session-level advisory lock on a dedicated connection. It is released explicitly,
or automatically by PostgreSQL if the process dies, so a crashed run never blocks future runs.
Other databases (SQLite in tests): an in-process lock.
"""

from __future__ import annotations

import threading
from collections.abc import Iterator
from contextlib import contextmanager

from sqlalchemy import text

from app.extensions import db

SYNC_LOCK_KEY = 815_204_001  # arbitrary application-wide constant
_local_lock = threading.Lock()


@contextmanager
def sync_lock() -> Iterator[bool]:
    """Yield True if the lock was acquired, False if another run holds it. Never blocks."""
    engine = db.engine
    if engine.dialect.name == "postgresql":
        connection = engine.connect()
        acquired = False
        try:
            acquired = bool(
                connection.execute(text("SELECT pg_try_advisory_lock(:key)"), {"key": SYNC_LOCK_KEY}).scalar()
            )
            connection.commit()
            yield acquired
        finally:
            if acquired:
                connection.execute(text("SELECT pg_advisory_unlock(:key)"), {"key": SYNC_LOCK_KEY})
                connection.commit()
            connection.close()
    else:
        acquired = _local_lock.acquire(blocking=False)
        try:
            yield acquired
        finally:
            if acquired:
                _local_lock.release()
