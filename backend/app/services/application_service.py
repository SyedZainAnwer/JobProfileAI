"""Application tracking: Kanban board, append-only timeline, document links and in-app reminders.

Nothing here contacts anyone: statuses are changed by you, reminders are shown in the app, no e-mails are sent.
"""

from __future__ import annotations

import logging
from datetime import date, datetime, time, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy import func, or_

from app.extensions import db
from app.models import (
    CLOSED_STATUSES,
    Application,
    ApplicationDocument,
    ApplicationEvent,
    ApplicationEventType,
    ApplicationStatus,
    DocumentType,
    Job,
    JobMatch,
    Reminder,
    ReminderKind,
    SavedJob,
)
from app.services import settings_service
from app.services.settings_service import ReminderSettings
from app.utils.time import utcnow

logger = logging.getLogger(__name__)

MAX_SNAPSHOT_CHARS = 60_000
STATUS_ORDER = list(ApplicationStatus)
# A status change is recorded as the matching timeline event, or as a generic "status changed".
STATUS_EVENTS: dict[ApplicationStatus, ApplicationEventType] = {
    ApplicationStatus.APPLIED: ApplicationEventType.APPLICATION_SUBMITTED,
    ApplicationStatus.RECRUITER_SCREENING: ApplicationEventType.RECRUITER_CONTACTED,
    ApplicationStatus.OFFER: ApplicationEventType.OFFER_RECEIVED,
    ApplicationStatus.REJECTED: ApplicationEventType.REJECTION_RECEIVED,
    ApplicationStatus.WITHDRAWN: ApplicationEventType.WITHDRAWN,
}
MANUAL_EVENTS = {
    ApplicationEventType.APPLICATION_SUBMITTED,
    ApplicationEventType.RECRUITER_CONTACTED,
    ApplicationEventType.INTERVIEW_SCHEDULED,
    ApplicationEventType.INTERVIEW_COMPLETED,
    ApplicationEventType.OFFER_RECEIVED,
    ApplicationEventType.REJECTION_RECEIVED,
    ApplicationEventType.FOLLOWED_UP,
    ApplicationEventType.NOTE,
}
DOC_FIELDS = {"cv_document_id": DocumentType.CV, "cover_letter_document_id": DocumentType.COVER_LETTER}


class ApplicationError(Exception):
    def __init__(self, status: int, code: str, message: str, details: Any = None) -> None:
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message
        self.details = details


# --- Queries -----------------------------------------------------------------------------------------------------


def list_applications(status: ApplicationStatus | None = None, q: str | None = None) -> list[Application]:
    query = db.select(Application)
    if status is not None:
        query = query.filter_by(status=status)
    if q:
        like = f"%{q.strip().lower()}%"
        query = query.where(
            or_(func.lower(Application.company).like(like), func.lower(Application.job_title).like(like))
        )
    rows = list(db.session.execute(query.order_by(Application.position, Application.id)).scalars())
    return sorted(rows, key=lambda a: STATUS_ORDER.index(a.status))


def get_application(application_id: int) -> Application:
    application = db.session.get(Application, application_id)
    if application is None:
        raise ApplicationError(404, "not_found", "Application not found.")
    return application


def for_job(job_id: int) -> Application | None:
    return db.session.execute(db.select(Application).filter_by(job_id=job_id)).scalar_one_or_none()


def open_reminders(application: Application) -> list[Reminder]:
    return [r for r in application.reminders if r.done_at is None]


# --- Timeline ----------------------------------------------------------------------------------------------------


def _event(
    application: Application,
    event_type: ApplicationEventType,
    *,
    note: str | None = None,
    occurred_at: datetime | None = None,
    from_status: ApplicationStatus | None = None,
    to_status: ApplicationStatus | None = None,
    automatic: bool = True,
) -> ApplicationEvent:
    now = utcnow()
    event = ApplicationEvent(
        event_type=event_type,
        occurred_at=occurred_at or now,
        from_status=from_status,
        to_status=to_status,
        note=note,
        automatic=automatic,
        created_at=now,
    )
    application.events.append(event)
    return event


def add_event(
    application: Application, event_type: ApplicationEventType, note: str | None, occurred_at: datetime | None
) -> ApplicationEvent:
    if event_type not in MANUAL_EVENTS:
        raise ApplicationError(422, "invalid_event", "This event type is recorded automatically.")
    if occurred_at and occurred_at > utcnow() + timedelta(minutes=5):
        raise ApplicationError(422, "invalid_event", "Events cannot be in the future. Use a reminder instead.")
    event = _event(application, event_type, note=note, occurred_at=occurred_at, automatic=False)
    db.session.commit()
    return event


# --- Kanban order ------------------------------------------------------------------------------------------------


def _place(application: Application, status: ApplicationStatus, position: int) -> None:
    """Put the application at `position` in the column of `status` and renumber both columns."""
    old_status = application.status
    column = [
        a
        for a in db.session.execute(
            db.select(Application).filter_by(status=status).order_by(Application.position, Application.id)
        ).scalars()
        if a.id != application.id
    ]
    column.insert(max(0, min(position, len(column))), application)
    application.status = status
    for index, item in enumerate(column):
        item.position = index
    if old_status != status:
        source = db.session.execute(
            db.select(Application)
            .filter_by(status=old_status)
            .where(Application.id != application.id)
            .order_by(Application.position, Application.id)
        ).scalars()
        for index, item in enumerate(source):
            item.position = index


# --- Create / update ---------------------------------------------------------------------------------------------


def _current_score(job_id: int | None) -> int | None:
    if job_id is None:
        return None
    match = db.session.execute(db.select(JobMatch).filter_by(job_id=job_id)).scalar_one_or_none()
    return match.overall_score if match else None


def create_from_job(job_id: int, *, status: ApplicationStatus, notes: str | None = None) -> Application:
    job = db.session.get(Job, job_id)
    if job is None:
        raise ApplicationError(404, "not_found", "Job not found.")
    existing = for_job(job_id)
    if existing is not None:
        raise ApplicationError(409, "already_tracked", "This job is already tracked.", {"application_id": existing.id})
    application = Application(
        job_id=job.id,
        company=job.company_name,
        job_title=job.title,
        job_url=job.application_url,
        description_snapshot=(job.description_text or "")[:MAX_SNAPSHOT_CHARS] or None,
        match_score=_current_score(job.id),
        status=ApplicationStatus.INTERESTED,
        position=0,
        notes=notes,
    )
    db.session.add(application)
    saved = db.session.execute(db.select(SavedJob).filter_by(job_id=job.id)).scalar_one_or_none()
    if saved is not None:
        _event(application, ApplicationEventType.JOB_SAVED, occurred_at=saved.saved_at)
    return _start(application, status)


def create_manual(
    *,
    company: str,
    job_title: str,
    job_url: str | None,
    description: str | None,
    status: ApplicationStatus,
    notes: str | None = None,
) -> Application:
    application = Application(
        company=company,
        job_title=job_title,
        job_url=job_url,
        description_snapshot=(description or "")[:MAX_SNAPSHOT_CHARS] or None,
        status=ApplicationStatus.INTERESTED,
        position=0,
        notes=notes,
    )
    db.session.add(application)
    return _start(application, status)


def _start(application: Application, status: ApplicationStatus) -> Application:
    _event(application, ApplicationEventType.APPLICATION_STARTED, to_status=ApplicationStatus.INTERESTED)
    db.session.flush()
    _place(application, ApplicationStatus.INTERESTED, 0)
    if status != ApplicationStatus.INTERESTED:
        _change_status(application, status)
    sync_reminders(application)
    db.session.commit()
    logger.info("Created application %s (%s)", application.id, application.status)
    return application


def _change_status(application: Application, status: ApplicationStatus, position: int = 0) -> None:
    old = application.status
    if old == status:
        return
    _place(application, status, position)
    event_type = STATUS_EVENTS.get(status, ApplicationEventType.STATUS_CHANGED)
    _event(application, event_type, from_status=old, to_status=status)
    if status == ApplicationStatus.APPLIED:
        application.applied_on = application.applied_on or date.today()
        # "Match score at application time": refresh the snapshot when you actually apply.
        application.match_score = _current_score(application.job_id) or application.match_score


def move(application: Application, status: ApplicationStatus, position: int) -> Application:
    """Kanban drag and drop: change column and/or order."""
    if application.status == status:
        _place(application, status, position)
    else:
        _change_status(application, status, position)
    sync_reminders(application)
    db.session.commit()
    return application


def _check_document(application: Application, field: str, document_id: int) -> ApplicationDocument:
    document = db.session.get(ApplicationDocument, document_id)
    if document is None or document.doc_type != DOC_FIELDS[field]:
        raise ApplicationError(422, "invalid_document", "Choose a document of the right type.")
    if application.job_id is None or document.job_id != application.job_id:
        raise ApplicationError(422, "invalid_document", "The document belongs to a different job.")
    return document


def update(application: Application, changes: dict[str, Any]) -> Application:
    """Apply a partial update (only the keys present). Status changes and links are recorded on the timeline."""
    changes = dict(changes)
    status = changes.pop("status", None)
    for field in DOC_FIELDS:
        if field in changes and changes[field] is not None and changes[field] != getattr(application, field):
            document = _check_document(application, field, changes[field])
            label = "CV" if document.doc_type == DocumentType.CV else "Cover letter"
            _event(application, ApplicationEventType.DOCUMENTS_LINKED, note=f"{label} version {document.version}")
    if "next_interview_at" in changes:
        when = changes["next_interview_at"]
        if when is not None and when != application.next_interview_at:
            _event(application, ApplicationEventType.INTERVIEW_SCHEDULED, note=f"Interview on {when.isoformat()}")
    for key, value in changes.items():
        setattr(application, key, value)
    if status is not None:
        _change_status(application, status)
    sync_reminders(application)
    db.session.commit()
    return application


def delete(application: Application) -> None:
    db.session.delete(application)
    db.session.commit()


def on_document_generated(document: ApplicationDocument) -> None:
    """Called after a document is generated: noted on the application's timeline if the job is tracked."""
    application = for_job(document.job_id)
    if application is None:
        return
    label = {"cv": "Tailored CV", "cover_letter": "Cover letter", "answers": "Application answers"}[document.doc_type]
    _event(application, ApplicationEventType.DOCUMENTS_GENERATED, note=f"{label} version {document.version}")
    db.session.commit()


# --- Reminders ---------------------------------------------------------------------------------------------------


def _local(day: date, settings: ReminderSettings) -> datetime:
    return datetime.combine(day, time(hour=settings.hour_of_day), tzinfo=ZoneInfo(settings.timezone))


def desired_reminders(
    application: Application, settings: ReminderSettings, now: datetime
) -> dict[str, tuple[ReminderKind, str, datetime]]:
    """auto_key -> (kind, title, due_at) the application should have right now."""
    if application.status in CLOSED_STATUSES:
        return {}
    wanted: dict[str, tuple[ReminderKind, str, datetime]] = {}
    company = application.company
    if application.status == ApplicationStatus.APPLIED and application.applied_on:
        wanted[f"follow_up:{application.applied_on.isoformat()}"] = (
            ReminderKind.FOLLOW_UP,
            f"Follow up with {company}",
            _local(application.applied_on + timedelta(days=settings.follow_up_days), settings),
        )
        wanted[f"review:{application.applied_on.isoformat()}"] = (
            ReminderKind.REVIEW,
            f"No answer from {company} yet – review this application",
            _local(application.applied_on + timedelta(days=settings.review_after_days), settings),
        )
    if application.follow_up_on:
        wanted[f"follow_up_on:{application.follow_up_on.isoformat()}"] = (
            ReminderKind.FOLLOW_UP,
            f"Follow up with {company} (your date)",
            _local(application.follow_up_on, settings),
        )
    if application.next_interview_at and application.next_interview_at > now:
        wanted[f"interview:{application.next_interview_at.isoformat()}"] = (
            ReminderKind.INTERVIEW,
            f"Interview with {company}",
            application.next_interview_at - timedelta(hours=settings.interview_hours_before),
        )
    return wanted


def sync_reminders(application: Application, settings: ReminderSettings | None = None) -> None:
    """Create, move or remove automatic reminders. Done reminders and your own reminders are never touched."""
    settings = settings or settings_service.get_reminder_settings()
    now = utcnow()
    wanted = desired_reminders(application, settings, now)
    existing = {r.auto_key: r for r in application.reminders if r.auto_key}
    for key, reminder in existing.items():
        if reminder.done_at is not None:
            continue
        if key not in wanted:
            application.reminders.remove(reminder)
        else:
            kind, title, due_at = wanted[key]
            reminder.kind, reminder.title, reminder.due_at = kind, title, due_at
    for key, (kind, title, due_at) in wanted.items():
        if key not in existing:
            application.reminders.append(Reminder(kind=kind, title=title, due_at=due_at, auto_key=key, created_at=now))


def resync_all() -> int:
    settings = settings_service.get_reminder_settings()
    applications = list(db.session.execute(db.select(Application)).scalars())
    for application in applications:
        sync_reminders(application, settings)
    db.session.commit()
    return len(applications)


def list_reminders(state: str = "open") -> list[Reminder]:
    query = db.select(Reminder).join(Application)
    if state == "open":
        query = query.where(Reminder.done_at.is_(None)).order_by(Reminder.due_at)
    elif state == "done":
        query = query.where(Reminder.done_at.is_not(None)).order_by(Reminder.done_at.desc())
    else:
        query = query.order_by(Reminder.due_at.desc())
    return list(db.session.execute(query.limit(500)).scalars())


def get_reminder(reminder_id: int) -> Reminder:
    reminder = db.session.get(Reminder, reminder_id)
    if reminder is None:
        raise ApplicationError(404, "not_found", "Reminder not found.")
    return reminder


def add_reminder(application: Application, title: str, due_at: datetime) -> Reminder:
    reminder = Reminder(kind=ReminderKind.CUSTOM, title=title, due_at=due_at, created_at=utcnow())
    application.reminders.append(reminder)
    db.session.commit()
    return reminder


def update_reminder(reminder: Reminder, changes: dict[str, Any]) -> Reminder:
    if "done" in changes:
        done = changes.pop("done")
        if done and reminder.done_at is None:
            reminder.done_at = utcnow()
            if reminder.kind == ReminderKind.FOLLOW_UP:
                _event(reminder.application, ApplicationEventType.FOLLOWED_UP, note=reminder.title)
        elif not done:
            reminder.done_at = None
    if "due_at" in changes and changes["due_at"] is not None:
        reminder.due_at = changes["due_at"]
    if changes.get("title"):
        reminder.title = changes["title"]
    db.session.commit()
    return reminder


def delete_reminder(reminder: Reminder) -> None:
    if reminder.auto_key:
        raise ApplicationError(409, "automatic_reminder", "Automatic reminders can be marked as done, not deleted.")
    db.session.delete(reminder)
    db.session.commit()
