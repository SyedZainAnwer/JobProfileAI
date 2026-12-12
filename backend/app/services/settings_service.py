"""Typed access to rows in app_settings."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field, field_validator, model_validator

from app.extensions import db
from app.models import AppSetting
from app.utils.time import ensure_utc, utcnow

COLLECTION_KEY = "collection"
MATCHING_KEY = "matching"
HEARTBEAT_KEY = "scheduler_heartbeat"
REMINDERS_KEY = "reminders"

DEFAULT_TARGET_KEYWORDS = [
    "developer",
    "entwickler",
    "engineer",
    "software",
    "frontend",
    "backend",
    "fullstack",
    "web",
    "programmer",
    "programmierer",
    "react",
    "python",
    "typescript",
    "javascript",
]
DEFAULT_EXCLUDE_KEYWORDS = [
    "sales",
    "vertrieb",
    "mechanical",
    "maschinenbau",
    "elektrotechnik",
    "electrical",
    "hardware",
    "civil",
    "bauingenieur",
    "verfahrenstechn",
    "field service",
    "service engineer",
    "servicetechniker",
    "recruiter",
    "process engineer",
    "quality engineer",
    "construction",
]


class CollectionSettings(BaseModel):
    auto_sync_enabled: bool = True
    interval_hours: int = Field(default=24, ge=1, le=168)
    target_keywords: list[str] = Field(default_factory=lambda: list(DEFAULT_TARGET_KEYWORDS), max_length=100)
    exclude_keywords: list[str] = Field(default_factory=lambda: list(DEFAULT_EXCLUDE_KEYWORDS), max_length=100)
    countries: list[str] = Field(default_factory=lambda: ["DE"], max_length=30)
    include_unknown_country: bool = True
    inactive_after_days: int = Field(default=14, ge=3, le=90)

    @field_validator("target_keywords", "exclude_keywords")
    @classmethod
    def _clean_keywords(cls, value: list[str]) -> list[str]:
        cleaned: list[str] = []
        for keyword in value:
            keyword = keyword.strip().lower()[:60]
            if keyword and keyword not in cleaned:
                cleaned.append(keyword)
        return cleaned

    @field_validator("countries")
    @classmethod
    def _iso_codes(cls, value: list[str]) -> list[str]:
        codes: list[str] = []
        for code in value:
            code = code.strip().upper()
            if len(code) != 2 or not code.isalpha():
                raise ValueError(f"not an ISO 3166-1 alpha-2 country code: {code!r}")
            if code not in codes:
                codes.append(code)
        return codes


class MatchingWeights(BaseModel):
    technical: int = Field(default=35, ge=0, le=100)
    experience: int = Field(default=25, ge=0, le=100)
    education: int = Field(default=15, ge=0, le=100)
    location_language: int = Field(default=15, ge=0, le=100)
    salary_employment: int = Field(default=10, ge=0, le=100)

    @model_validator(mode="after")
    def _sum(self) -> MatchingWeights:
        if sum(self.model_dump().values()) != 100:
            raise ValueError("weights must add up to 100")
        return self


class MatchingSettings(BaseModel):
    weights: MatchingWeights = Field(default_factory=MatchingWeights)


class ReminderSettings(BaseModel):
    """Intervals for automatic in-app reminders. Nothing is ever e-mailed."""

    follow_up_days: int = Field(default=7, ge=1, le=60, description="Follow up this many days after applying")
    review_after_days: int = Field(default=21, ge=1, le=120, description="Review an unanswered application after")
    interview_hours_before: int = Field(default=24, ge=1, le=168)
    hour_of_day: int = Field(default=9, ge=0, le=23, description="Local time for date-based reminders")
    timezone: str = Field(default="Europe/Berlin", max_length=64)

    @field_validator("timezone")
    @classmethod
    def _zone(cls, value: str) -> str:
        from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

        try:
            ZoneInfo(value)
        except (ZoneInfoNotFoundError, ValueError) as exc:
            raise ValueError(f"unknown time zone: {value!r}") from exc
        return value

    @model_validator(mode="after")
    def _order(self) -> ReminderSettings:
        if self.review_after_days <= self.follow_up_days:
            raise ValueError("review_after_days must be greater than follow_up_days")
        return self


def _get_row(key: str) -> AppSetting | None:
    return db.session.execute(db.select(AppSetting).filter_by(key=key)).scalar_one_or_none()


def _put(key: str, value: dict[str, Any]) -> None:
    row = _get_row(key)
    if row is None:
        db.session.add(AppSetting(key=key, value=value))
    else:
        row.value = value


def get_collection_settings() -> CollectionSettings:
    row = _get_row(COLLECTION_KEY)
    return CollectionSettings.model_validate(row.value if row else {})


def save_collection_settings(settings: CollectionSettings) -> CollectionSettings:
    _put(COLLECTION_KEY, settings.model_dump(mode="json"))
    db.session.commit()
    return settings


def get_matching_settings() -> MatchingSettings:
    row = _get_row(MATCHING_KEY)
    return MatchingSettings.model_validate(row.value if row else {})


def save_matching_settings(settings: MatchingSettings) -> MatchingSettings:
    _put(MATCHING_KEY, settings.model_dump(mode="json"))
    db.session.commit()
    return settings


def get_reminder_settings() -> ReminderSettings:
    row = _get_row(REMINDERS_KEY)
    return ReminderSettings.model_validate(row.value if row else {})


def save_reminder_settings(settings: ReminderSettings) -> ReminderSettings:
    _put(REMINDERS_KEY, settings.model_dump(mode="json"))
    db.session.commit()
    return settings


def record_heartbeat() -> None:
    _put(HEARTBEAT_KEY, {"at": utcnow().isoformat()})
    db.session.commit()


def last_heartbeat() -> datetime | None:
    row = _get_row(HEARTBEAT_KEY)
    if not row or not row.value.get("at"):
        return None
    try:
        return ensure_utc(datetime.fromisoformat(row.value["at"]))
    except ValueError:
        return None
