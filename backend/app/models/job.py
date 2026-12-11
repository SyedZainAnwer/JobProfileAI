from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import Boolean, ForeignKey, Index, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.extensions import db
from app.models.base import JSONType, TimestampMixin, UTCDateTime, str_enum
from app.models.enums import EmploymentType, Seniority, WorkMode
from app.models.job_source import JobSource


class Job(TimestampMixin, db.Model):
    """A normalised vacancy. Unknown information is stored as NULL / 'unknown', never guessed."""

    __tablename__ = "jobs"
    __table_args__ = (
        UniqueConstraint("source_id", "external_id"),
        Index("ix_jobs_active_published", "is_active", "published_at"),
        Index("ix_jobs_company_normalized", "company_normalized"),
        Index("ix_jobs_city", "city"),
        Index("ix_jobs_fingerprint", "fingerprint"),
        Index("ix_jobs_first_seen_at", "first_seen_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    source_id: Mapped[int] = mapped_column(ForeignKey("job_sources.id"), nullable=False)
    external_id: Mapped[str] = mapped_column(String(255), nullable=False)

    title: Mapped[str] = mapped_column(String(500), nullable=False)
    title_normalized: Mapped[str] = mapped_column(String(500), nullable=False)
    company_name: Mapped[str] = mapped_column(String(255), nullable=False)
    company_normalized: Mapped[str] = mapped_column(String(255), nullable=False)
    company_website: Mapped[str | None] = mapped_column(String(1000))

    location_raw: Mapped[str | None] = mapped_column(String(500))
    city: Mapped[str | None] = mapped_column(String(120))
    region: Mapped[str | None] = mapped_column(String(120))
    country: Mapped[str | None] = mapped_column(String(2))  # ISO 3166-1 alpha-2

    work_mode: Mapped[WorkMode] = mapped_column(
        str_enum(WorkMode, "work_mode"), nullable=False, default=WorkMode.UNKNOWN
    )
    employment_type: Mapped[EmploymentType] = mapped_column(
        str_enum(EmploymentType, "employment_type"), nullable=False, default=EmploymentType.UNKNOWN
    )
    seniority: Mapped[Seniority] = mapped_column(
        str_enum(Seniority, "seniority"), nullable=False, default=Seniority.UNKNOWN
    )

    description_html: Mapped[str | None] = mapped_column(Text)  # stored for reprocessing, never rendered
    description_text: Mapped[str | None] = mapped_column(Text)
    description_language: Mapped[str | None] = mapped_column(String(8))  # 'en', 'de' or NULL
    tags: Mapped[list[str]] = mapped_column(JSONType, nullable=False, default=list)

    salary_min: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    salary_max: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    salary_currency: Mapped[str | None] = mapped_column(String(3))
    salary_period: Mapped[str | None] = mapped_column(String(10))  # 'year', 'month', 'hour'

    application_url: Mapped[str | None] = mapped_column(String(2000))
    published_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    source_updated_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    first_seen_at: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False)
    last_seen_at: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    duplicate_of_id: Mapped[int | None] = mapped_column(ForeignKey("jobs.id", ondelete="SET NULL"))

    # Source payload with personal data (e.g. recruiter contacts) removed by the collector.
    raw_payload: Mapped[dict[str, Any]] = mapped_column(JSONType, nullable=False, default=dict)

    source: Mapped[JobSource] = relationship(lazy="joined")
    duplicate_of: Mapped[Job | None] = relationship(remote_side=[id])
