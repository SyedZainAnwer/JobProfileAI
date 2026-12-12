from __future__ import annotations

from flask_openapi3 import APIBlueprint, Tag

from app.api.responses import ApiError, ok
from app.models import Application, ApplicationDocument, Reminder
from app.schemas.applications import (
    ApplicationCreate,
    ApplicationDetailOut,
    ApplicationListQuery,
    ApplicationPatch,
    ApplicationPath,
    ApplicationRef,
    ApplicationSummaryOut,
    DocumentRef,
    EventIn,
    EventOut,
    MoveBody,
    ReminderIn,
    ReminderListQuery,
    ReminderOut,
    ReminderPatch,
    ReminderPath,
    ReminderWithApplicationOut,
)
from app.services import application_service, settings_service
from app.services.application_service import ApplicationError
from app.services.settings_service import ReminderSettings
from app.utils.time import utcnow

bp = APIBlueprint("applications", __name__, url_prefix="/api/v1", abp_tags=[Tag(name="applications")])


def _raise(exc: ApplicationError):
    raise ApiError(exc.status, exc.code, exc.message, exc.details) from exc


def reminder_out(reminder: Reminder) -> ReminderOut:
    return ReminderOut(
        id=reminder.id,
        application_id=reminder.application_id,
        kind=reminder.kind,
        title=reminder.title,
        due_at=reminder.due_at,
        automatic=reminder.auto_key is not None,
        done_at=reminder.done_at,
    )


def _doc(document: ApplicationDocument | None) -> DocumentRef | None:
    if document is None:
        return None
    return DocumentRef(
        id=document.id,
        doc_type=document.doc_type,
        version=document.version,
        language=document.language,
        approved_at=document.approved_at,
    )


def summary_fields(application: Application) -> dict:
    now = utcnow()
    pending = application_service.open_reminders(application)
    return {
        "id": application.id,
        "job_id": application.job_id,
        "company": application.company,
        "job_title": application.job_title,
        "status": application.status,
        "position": application.position,
        "match_score": application.match_score,
        "applied_on": application.applied_on,
        "follow_up_on": application.follow_up_on,
        "next_interview_at": application.next_interview_at,
        "next_reminder": reminder_out(pending[0]) if pending else None,
        "overdue_reminders": sum(1 for r in pending if r.due_at <= now),
        "updated_at": application.updated_at,
    }


def _detail(application: Application) -> ApplicationDetailOut:
    return ApplicationDetailOut(
        **summary_fields(application),
        job_url=application.job_url,
        description_snapshot=application.description_snapshot,
        job_active=application.job.is_active if application.job else None,
        cv_document=_doc(application.cv_document),
        cover_letter_document=_doc(application.cover_letter_document),
        recruiter_name=application.recruiter_name,
        recruiter_email=application.recruiter_email,
        recruiter_phone=application.recruiter_phone,
        interview_notes=application.interview_notes,
        salary_offered=application.salary_offered,
        salary_currency=application.salary_currency,
        notes=application.notes,
        created_at=application.created_at,
        events=[EventOut.model_validate(e) for e in application.events],
        reminders=[reminder_out(r) for r in application.reminders],
    )


def _application(application_id: int) -> Application:
    try:
        return application_service.get_application(application_id)
    except ApplicationError as exc:
        _raise(exc)
        raise


@bp.get("/applications", responses={200: ApplicationSummaryOut})
def list_applications(query: ApplicationListQuery):
    """All applications in board order (status, then position)."""
    rows = application_service.list_applications(query.status, query.q)
    return ok([ApplicationSummaryOut(**summary_fields(a)) for a in rows])


@bp.post("/applications", responses={201: ApplicationDetailOut})
def create_application(body: ApplicationCreate):
    """Start tracking a job. `409 already_tracked` (with `details.application_id`) if the job is tracked."""
    try:
        if body.job_id is not None:
            application = application_service.create_from_job(body.job_id, status=body.status, notes=body.notes)
        else:
            application = application_service.create_manual(
                company=body.company or "",
                job_title=body.job_title or "",
                job_url=body.job_url,
                description=body.description,
                status=body.status,
                notes=body.notes,
            )
    except ApplicationError as exc:
        _raise(exc)
    return ok(_detail(application), status=201)


@bp.get("/applications/<int:application_id>", responses={200: ApplicationDetailOut})
def get_application(path: ApplicationPath):
    return ok(_detail(_application(path.application_id)))


@bp.patch("/applications/<int:application_id>", responses={200: ApplicationDetailOut})
def patch_application(path: ApplicationPath, body: ApplicationPatch):
    """Change fields or the status. Status changes and document links are added to the timeline."""
    application = _application(path.application_id)
    try:
        application_service.update(application, body.model_dump(exclude_unset=True))
    except ApplicationError as exc:
        _raise(exc)
    return ok(_detail(application))


@bp.post("/applications/<int:application_id>/move", responses={200: ApplicationSummaryOut})
def move_application(path: ApplicationPath, body: MoveBody):
    """Kanban drag and drop: new column and position."""
    application = application_service.move(_application(path.application_id), body.status, body.position)
    return ok(ApplicationSummaryOut(**summary_fields(application)))


@bp.delete("/applications/<int:application_id>")
def delete_application(path: ApplicationPath):
    """Delete an application with its timeline and reminders. Generated documents are kept."""
    application_service.delete(_application(path.application_id))
    return ok({"deleted": True})


@bp.post("/applications/<int:application_id>/events", responses={201: EventOut})
def add_event(path: ApplicationPath, body: EventIn):
    """Record something that happened (recruiter call, interview done, note …)."""
    application = _application(path.application_id)
    try:
        event = application_service.add_event(application, body.event_type, body.note, body.occurred_at)
    except ApplicationError as exc:
        _raise(exc)
    return ok(EventOut.model_validate(event), status=201)


@bp.post("/applications/<int:application_id>/reminders", responses={201: ReminderOut})
def add_reminder(path: ApplicationPath, body: ReminderIn):
    reminder = application_service.add_reminder(_application(path.application_id), body.title, body.due_at)
    return ok(reminder_out(reminder), status=201)


@bp.get("/reminders", responses={200: ReminderWithApplicationOut})
def list_reminders(query: ReminderListQuery):
    """In-app reminders (nothing is e-mailed). `meta.overdue` counts open reminders that are due."""
    now = utcnow()
    reminders = application_service.list_reminders(query.state)
    data = [
        ReminderWithApplicationOut(
            **reminder_out(r).model_dump(),
            application=ApplicationRef(
                id=r.application.id,
                company=r.application.company,
                job_title=r.application.job_title,
                status=r.application.status,
            ),
        )
        for r in reminders
    ]
    overdue = sum(1 for r in reminders if r.done_at is None and r.due_at <= now)
    return ok(data, meta={"overdue": overdue})


def _reminder(reminder_id: int) -> Reminder:
    try:
        return application_service.get_reminder(reminder_id)
    except ApplicationError as exc:
        _raise(exc)
        raise


@bp.patch("/reminders/<int:reminder_id>", responses={200: ReminderOut})
def patch_reminder(path: ReminderPath, body: ReminderPatch):
    """Mark done / not done, snooze (`due_at`) or rename."""
    reminder = application_service.update_reminder(_reminder(path.reminder_id), body.model_dump(exclude_unset=True))
    return ok(reminder_out(reminder))


@bp.delete("/reminders/<int:reminder_id>")
def delete_reminder(path: ReminderPath):
    try:
        application_service.delete_reminder(_reminder(path.reminder_id))
    except ApplicationError as exc:
        _raise(exc)
    return ok({"deleted": True})


@bp.get("/settings/reminders", responses={200: ReminderSettings})
def get_reminder_settings():
    return ok(settings_service.get_reminder_settings())


@bp.put("/settings/reminders", responses={200: ReminderSettings})
def put_reminder_settings(body: ReminderSettings):
    """Save intervals; open automatic reminders are moved to the new dates."""
    settings = settings_service.save_reminder_settings(body)
    application_service.resync_all()
    return ok(settings)
