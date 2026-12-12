from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, StringConstraints, model_validator

from app.models.enums import ApplicationEventType, ApplicationStatus, DocumentType, ReminderKind

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=255)]
Url = Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000, pattern=r"^https?://\S+$")]


class ApplicationCreate(BaseModel):
    """Track a job from the database (`job_id`) or enter one by hand (`company` + `job_title`)."""

    job_id: int | None = Field(default=None, ge=1)
    company: Name | None = None
    job_title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)] | None = None
    job_url: Url | None = None
    description: str | None = Field(default=None, max_length=60_000)
    status: ApplicationStatus = ApplicationStatus.INTERESTED
    notes: str | None = Field(default=None, max_length=10_000)

    @model_validator(mode="after")
    def _source(self) -> ApplicationCreate:
        if self.job_id is None and not (self.company and self.job_title):
            raise ValueError("give job_id, or company and job_title")
        return self


class ApplicationPatch(BaseModel):
    """Only the fields you send are changed; send null to clear a field."""

    status: ApplicationStatus | None = None
    company: Name | None = None
    job_title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)] | None = None
    job_url: Url | None = None
    applied_on: date | None = None
    follow_up_on: date | None = None
    cv_document_id: int | None = Field(default=None, ge=1)
    cover_letter_document_id: int | None = Field(default=None, ge=1)
    recruiter_name: str | None = Field(default=None, max_length=200)
    recruiter_email: str | None = Field(default=None, max_length=254, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    recruiter_phone: str | None = Field(default=None, max_length=50, pattern=r"^[0-9+()./ -]{5,50}$")
    next_interview_at: AwareDatetime | None = None
    interview_notes: str | None = Field(default=None, max_length=10_000)
    salary_offered: Decimal | None = Field(default=None, ge=0, le=10_000_000)
    salary_currency: str | None = Field(default=None, pattern=r"^[A-Z]{3}$")
    notes: str | None = Field(default=None, max_length=10_000)

    @model_validator(mode="after")
    def _required_stay_set(self) -> ApplicationPatch:
        for name in ("status", "company", "job_title"):
            if name in self.model_fields_set and getattr(self, name) is None:
                raise ValueError(f"{name} cannot be cleared")
        return self


class MoveBody(BaseModel):
    status: ApplicationStatus
    position: int = Field(default=0, ge=0, le=10_000)


class EventIn(BaseModel):
    event_type: ApplicationEventType
    note: str | None = Field(default=None, max_length=2000)
    occurred_at: AwareDatetime | None = None


class ReminderIn(BaseModel):
    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=300)]
    due_at: AwareDatetime


class ReminderPatch(BaseModel):
    done: bool | None = None
    due_at: AwareDatetime | None = None
    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=300)] | None = None


class ApplicationListQuery(BaseModel):
    status: ApplicationStatus | None = None
    q: str | None = Field(default=None, max_length=200)


class ReminderListQuery(BaseModel):
    state: Literal["open", "done", "all"] = "open"


class ApplicationPath(BaseModel):
    application_id: int = Field(ge=1)


class ReminderPath(BaseModel):
    reminder_id: int = Field(ge=1)


class ReminderOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    application_id: int
    kind: ReminderKind
    title: str
    due_at: datetime
    automatic: bool
    done_at: datetime | None


class ApplicationRef(BaseModel):
    id: int
    company: str
    job_title: str
    status: ApplicationStatus


class ReminderWithApplicationOut(ReminderOut):
    application: ApplicationRef


class EventOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    event_type: ApplicationEventType
    occurred_at: datetime
    from_status: ApplicationStatus | None
    to_status: ApplicationStatus | None
    note: str | None
    automatic: bool


class DocumentRef(BaseModel):
    id: int
    doc_type: DocumentType
    version: int
    language: str
    approved_at: datetime | None


class ApplicationSummaryOut(BaseModel):
    id: int
    job_id: int | None
    company: str
    job_title: str
    status: ApplicationStatus
    position: int
    match_score: int | None
    applied_on: date | None
    follow_up_on: date | None
    next_interview_at: datetime | None
    next_reminder: ReminderOut | None
    overdue_reminders: int
    updated_at: datetime


class ApplicationDetailOut(ApplicationSummaryOut):
    job_url: str | None
    description_snapshot: str | None
    job_active: bool | None  # None when no job is linked
    cv_document: DocumentRef | None
    cover_letter_document: DocumentRef | None
    recruiter_name: str | None
    recruiter_email: str | None
    recruiter_phone: str | None
    interview_notes: str | None
    salary_offered: Decimal | None
    salary_currency: str | None
    notes: str | None
    created_at: datetime
    events: list[EventOut]
    reminders: list[ReminderOut]
