from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import EmploymentType, Seniority, WorkMode


class JobListQuery(BaseModel):
    q: str | None = Field(default=None, max_length=200)
    city: str | None = Field(default=None, max_length=120)
    company: str | None = Field(default=None, max_length=255)
    source: str | None = Field(default=None, max_length=50)
    work_mode: WorkMode | None = None
    employment_type: EmploymentType | None = None
    seniority: Seniority | None = None
    language: Literal["en", "de"] | None = None
    include_inactive: bool = False
    include_duplicates: bool = False
    sort: Literal["published_at", "first_seen_at", "title", "company"] = "published_at"
    order: Literal["asc", "desc"] = "desc"
    page: int = Field(default=1, ge=1, le=10_000)
    page_size: int = Field(default=20, ge=1, le=100)


class JobPath(BaseModel):
    job_id: int = Field(ge=1)


class SourceRef(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    key: str
    name: str


class SalaryOut(BaseModel):
    min: Decimal | None
    max: Decimal | None
    currency: str | None
    period: str | None


class JobSummaryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    company_name: str
    location_raw: str | None
    city: str | None
    country: str | None
    work_mode: WorkMode
    employment_type: EmploymentType
    seniority: Seniority
    description_language: str | None
    salary: SalaryOut | None
    published_at: datetime | None
    first_seen_at: datetime
    is_active: bool
    duplicate_of_id: int | None
    application_url: str | None
    source: SourceRef

    @classmethod
    def from_job(cls, job) -> JobSummaryOut:
        return cls.model_validate({**_common(job)})


class JobDetailOut(JobSummaryOut):
    region: str | None
    company_website: str | None
    description_text: str | None
    tags: list[str]
    source_updated_at: datetime | None
    last_seen_at: datetime
    external_id: str

    @classmethod
    def from_job(cls, job) -> JobDetailOut:
        return cls.model_validate(
            {
                **_common(job),
                "region": job.region,
                "company_website": job.company_website,
                "description_text": job.description_text,
                "tags": job.tags or [],
                "source_updated_at": job.source_updated_at,
                "last_seen_at": job.last_seen_at,
                "external_id": job.external_id,
            }
        )


def _common(job) -> dict:
    has_salary = job.salary_min is not None or job.salary_max is not None
    return {
        "id": job.id,
        "title": job.title,
        "company_name": job.company_name,
        "location_raw": job.location_raw,
        "city": job.city,
        "country": job.country,
        "work_mode": job.work_mode,
        "employment_type": job.employment_type,
        "seniority": job.seniority,
        "description_language": job.description_language,
        "salary": (
            {"min": job.salary_min, "max": job.salary_max, "currency": job.salary_currency, "period": job.salary_period}
            if has_salary
            else None
        ),
        "published_at": job.published_at,
        "first_seen_at": job.first_seen_at,
        "is_active": job.is_active,
        "duplicate_of_id": job.duplicate_of_id,
        "application_url": job.application_url,
        "source": SourceRef.model_validate(job.source),
    }
