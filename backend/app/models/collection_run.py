from __future__ import annotations

from datetime import datetime

from sqlalchemy import ForeignKey, Index, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.extensions import db
from app.models.base import TimestampMixin, UTCDateTime, str_enum
from app.models.enums import RunStatus, RunTrigger
from app.models.job_source import JobSource


class RunCounters:
    """Counter columns shared by a run and its per-source results."""

    fetched: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    updated: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    unchanged: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    duplicates: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    filtered_out: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    invalid: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    failed_requests: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    deactivated: Mapped[int] = mapped_column(Integer, nullable=False, default=0)


COUNTER_FIELDS = (
    "fetched",
    "created",
    "updated",
    "unchanged",
    "duplicates",
    "filtered_out",
    "invalid",
    "failed_requests",
    "deactivated",
)


class CollectionRun(RunCounters, TimestampMixin, db.Model):
    __tablename__ = "collection_runs"
    __table_args__ = (Index("ix_collection_runs_status", "status"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    trigger: Mapped[RunTrigger] = mapped_column(str_enum(RunTrigger, "run_trigger"), nullable=False)
    status: Mapped[RunStatus] = mapped_column(
        str_enum(RunStatus, "run_status"), nullable=False, default=RunStatus.QUEUED
    )
    requested_sources: Mapped[str | None] = mapped_column(String(255))  # comma-separated keys, NULL = all
    started_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    finished_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    error_message: Mapped[str | None] = mapped_column(String(500))

    source_results: Mapped[list[CollectionRunSource]] = relationship(
        back_populates="run", cascade="all, delete-orphan", order_by="CollectionRunSource.id"
    )


class CollectionRunSource(RunCounters, TimestampMixin, db.Model):
    __tablename__ = "collection_run_sources"

    id: Mapped[int] = mapped_column(primary_key=True)
    run_id: Mapped[int] = mapped_column(
        ForeignKey("collection_runs.id", ondelete="CASCADE"), nullable=False, index=True
    )
    source_id: Mapped[int] = mapped_column(ForeignKey("job_sources.id"), nullable=False)
    status: Mapped[RunStatus] = mapped_column(
        str_enum(RunStatus, "run_source_status"), nullable=False, default=RunStatus.RUNNING
    )
    started_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    finished_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    error_message: Mapped[str | None] = mapped_column(String(500))

    run: Mapped[CollectionRun] = relationship(back_populates="source_results")
    source: Mapped[JobSource] = relationship(lazy="joined")
