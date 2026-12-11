"""Single-user authentication helpers."""

from __future__ import annotations

import threading
import time
from collections import defaultdict, deque

from app.extensions import db
from app.models import User

MAX_FAILURES = 5
WINDOW_SECONDS = 15 * 60


class LoginThrottle:
    """In-memory failed-login limiter per client address (single-process, best effort)."""

    def __init__(self) -> None:
        self._failures: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def _prune(self, key: str, now: float) -> deque[float]:
        attempts = self._failures[key]
        while attempts and now - attempts[0] > WINDOW_SECONDS:
            attempts.popleft()
        return attempts

    def is_blocked(self, key: str) -> bool:
        with self._lock:
            return len(self._prune(key, time.monotonic())) >= MAX_FAILURES

    def record_failure(self, key: str) -> None:
        with self._lock:
            self._prune(key, time.monotonic()).append(time.monotonic())

    def reset(self, key: str) -> None:
        with self._lock:
            self._failures.pop(key, None)


throttle = LoginThrottle()


def authenticate(email: str, password: str) -> User | None:
    user = db.session.execute(db.select(User).filter_by(email=email.strip().lower())).scalar_one_or_none()
    if user is None:
        # Spend comparable time so response timing does not reveal whether the e-mail exists.
        User(email="", password_hash="").set_password(password)
        return None
    return user if user.check_password(password) else None


def create_or_update_user(email: str, password: str) -> tuple[User, bool]:
    email = email.strip().lower()
    user = db.session.execute(db.select(User).filter_by(email=email)).scalar_one_or_none()
    created = user is None
    if created:
        user = User(email=email, password_hash="")
        db.session.add(user)
    user.set_password(password)
    db.session.commit()
    return user, created
