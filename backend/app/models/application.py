"""Job applications, their timeline and reminders (Phase 4).

An application keeps a snapshot of the job (title, company, URL, description, match score) so it survives when the
job disappears from the source or is deleted. Events are an append-only history.
"""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import Date, ForeignKey, Index, Integer, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.extensions import db
from app.models.base import TimestampMixin, UTCDateTime, str_enum
from app.models.document import ApplicationDocument
from app.models.enums import ApplicationEventType, ApplicationStatus, ReminderKind
from app.models.job import Job


class Application(TimestampMixin, db.Model):
    __tablename__ = "applications"
    __table_args__ = (Index("ix_applications_status_position", "status", "position"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    # One application per job; NULL for applications entered by hand or whose job was deleted.
    job_id: Mapped[int | None] = mapped_column(ForeignKey("jobs.id", ondelete="SET NULL"), unique=True)

    company: Mapped[str] = mapped_column(String(255), nullable=False)
    job_title: Mapped[str] = mapped_column(String(500), nullable=False)
    job_url: Mapped[str | None] = mapped_column(String(2000))
    description_snapshot: Mapped[str | None] = mapped_column(Text)
    match_score: Mapped[int | None] = mapped_column(Integer)  # at creation, refreshed when marked as applied

    status: Mapped[ApplicationStatus] = mapped_column(
        str_enum(ApplicationStatus, "application_status"), nullable=False, default=ApplicationStatus.INTERESTED
    )
    position: Mapped[int] = mapped_column(Integer, nullable=False, default=0)  # order within the Kanban column
    applied_on: Mapped[date | None] = mapped_column(Date)
    follow_up_on: Mapped[date | None] = mapped_column(Date)

    cv_document_id: Mapped[int | None] = mapped_column(ForeignKey("application_documents.id", ondelete="SET NULL"))
    cover_letter_document_id: Mapped[int | None] = mapped_column(
        ForeignKey("application_documents.id", ondelete="SET NULL")
    )

    recruiter_name: Mapped[str | None] = mapped_column(String(200))
    recruiter_email: Mapped[str | None] = mapped_column(String(254))
    recruiter_phone: Mapped[str | None] = mapped_column(String(50))
    next_interview_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    interview_notes: Mapped[str | None] = mapped_column(Text)
    salary_offered: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    salary_currency: Mapped[str | None] = mapped_column(String(3))
    notes: Mapped[str | None] = mapped_column(Text)

    job: Mapped[Job | None] = relationship()
    cv_document: Mapped[ApplicationDocument | None] = relationship(foreign_keys=[cv_document_id])
    cover_letter_document: Mapped[ApplicationDocument | None] = relationship(foreign_keys=[cover_letter_document_id])
    events: Mapped[list[ApplicationEvent]] = relationship(
        back_populates="application",
        cascade="all, delete-orphan",
        order_by="(ApplicationEvent.occurred_at.desc(), ApplicationEvent.id.desc())",
    )
    reminders: Mapped[list[Reminder]] = relationship(
        back_populates="application", cascade="all, delete-orphan", order_by="Reminder.due_at"
    )


class ApplicationEvent(db.Model):
    __tablename__ = "application_events"

    id: Mapped[int] = mapped_column(primary_key=True)
    application_id: Mapped[int] = mapped_column(
        ForeignKey("applications.id", ondelete="CASCADE"), nullable=False, index=True
    )
    event_type: Mapped[ApplicationEventType] = mapped_column(
        str_enum(ApplicationEventType, "application_event_type"), nullable=False
    )
    occurred_at: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False)
    from_status: Mapped[ApplicationStatus | None] = mapped_column(str_enum(ApplicationStatus, "event_from_status"))
    to_status: Mapped[ApplicationStatus | None] = mapped_column(str_enum(ApplicationStatus, "event_to_status"))
    note: Mapped[str | None] = mapped_column(String(2000))
    automatic: Mapped[bool] = mapped_column(default=True, nullable=False)  # False = added by you
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False)

    application: Mapped[Application] = relationship(back_populates="events")


class Reminder(db.Model):
    """In-app reminder. Nothing is e-mailed. Automatic reminders carry an `auto_key` so they are created once."""

    __tablename__ = "reminders"
    __table_args__ = (UniqueConstraint("application_id", "auto_key"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    application_id: Mapped[int] = mapped_column(
        ForeignKey("applications.id", ondelete="CASCADE"), nullable=False, index=True
    )
    kind: Mapped[ReminderKind] = mapped_column(str_enum(ReminderKind, "reminder_kind"), nullable=False)
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    due_at: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False, index=True)
    auto_key: Mapped[str | None] = mapped_column(String(100))
    done_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False)

    application: Mapped[Application] = relationship(back_populates="reminders")
