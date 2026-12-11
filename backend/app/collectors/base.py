"""Collector interface. A collector fetches raw listings from one provider and normalises them."""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Iterator
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any, ClassVar

from pydantic import BaseModel

from app.collectors.http import HttpClient
from app.normalization.models import NormalizedJob


class CollectorError(Exception):
    """The source could not be collected at all (e.g. first page failed, unexpected format)."""


@dataclass
class CollectorStats:
    failed_requests: int = 0
    errors: list[str] = field(default_factory=list)

    def record_failure(self, message: str) -> None:
        self.failed_requests += 1
        if len(self.errors) < 10:
            self.errors.append(message)


class BaseCollector(ABC):
    key: ClassVar[str]
    display_name: ClassVar[str]
    config_model: ClassVar[type[BaseModel]]
    # When True, listings whose country cannot be determined are dropped by the relevance filter.
    requires_known_country: ClassVar[bool] = False

    def __init__(self, http: HttpClient, config: dict[str, Any] | None = None) -> None:
        self.http = http
        self.config = self.config_model.model_validate(config or {})
        self.stats = CollectorStats()

    @abstractmethod
    def fetch(self) -> Iterator[dict[str, Any]]:
        """Yield raw listings. Record recoverable request failures in self.stats.

        Raise CollectorError when nothing could be fetched.
        """

    @abstractmethod
    def normalize(self, raw: dict[str, Any]) -> NormalizedJob:
        """Map one raw listing to NormalizedJob. Raise ValueError/ValidationError if unusable."""


def parse_iso_datetime(value: Any) -> datetime | None:
    if not value or not isinstance(value, str):
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=UTC)


def parse_unix_timestamp(value: Any) -> datetime | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        seconds = float(value)
    except (TypeError, ValueError):
        return None
    if seconds <= 0:
        return None
    if seconds > 10**11:  # milliseconds
        seconds /= 1000
    try:
        return datetime.fromtimestamp(seconds, tz=UTC)
    except (OverflowError, OSError, ValueError):
        return None
