"""The source-independent shape every collector must produce."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.enums import EmploymentType, Seniority, WorkMode


class NormalizedJob(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    external_id: str = Field(min_length=1, max_length=255)
    title: str = Field(min_length=1, max_length=500)
    company_name: str = Field(min_length=1, max_length=255)
    company_website: str | None = Field(default=None, max_length=1000)

    location_raw: str | None = Field(default=None, max_length=500)
    city: str | None = Field(default=None, max_length=120)
    region: str | None = Field(default=None, max_length=120)
    country: str | None = Field(default=None, min_length=2, max_length=2)

    work_mode: WorkMode = WorkMode.UNKNOWN
    employment_type: EmploymentType = EmploymentType.UNKNOWN
    seniority: Seniority = Seniority.UNKNOWN

    description_html: str | None = None
    description_text: str | None = None
    description_language: str | None = None
    tags: list[str] = Field(default_factory=list)

    salary_min: Decimal | None = None
    salary_max: Decimal | None = None
    salary_currency: str | None = Field(default=None, max_length=3)
    salary_period: str | None = None

    application_url: str | None = Field(default=None, max_length=2000)
    published_at: datetime | None = None
    source_updated_at: datetime | None = None

    raw_payload: dict[str, Any] = Field(default_factory=dict)

    @field_validator("application_url", "company_website")
    @classmethod
    def _http_only(cls, value: str | None) -> str | None:
        # Only allow http(s) links: these are rendered as clickable links in the UI.
        if value and not value.lower().startswith(("http://", "https://")):
            return None
        return value or None

    @field_validator("tags")
    @classmethod
    def _clean_tags(cls, value: list[str]) -> list[str]:
        seen: list[str] = []
        for tag in value:
            tag = str(tag).strip()
            if tag and tag not in seen:
                seen.append(tag[:80])
        return seen[:30]
