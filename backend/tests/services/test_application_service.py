from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest

from app.extensions import db
from app.models import (
    Application,
    ApplicationEventType,
    ApplicationStatus,
    DocumentType,
    ReminderKind,
    SavedJob,
)
from app.services import application_service, document_service, settings_service
from app.services.application_service import ApplicationError
from app.services.settings_service import ReminderSettings
from app.utils.time import utcnow
from tests.conftest import make_job

S = ApplicationStatus
E = ApplicationEventType


def events(application: Application) -> list[ApplicationEventType]:
    return [e.event_type for e in reversed(application.events)]  # oldest first


def open_keys(application: Application) -> set[str]:
    return {r.auto_key.split(":")[0] for r in application.reminders if r.done_at is None and r.auto_key}


@pytest.fixture
def job(with_profile):
    return make_job()


def test_create_from_job_snapshots_the_job(job):
    db.session.add(SavedJob(job_id=job.id, saved_at=utcnow() - timedelta(days=2)))
    db.session.commit()
    application = application_service.create_from_job(job.id, status=S.INTERESTED)
    assert application.company == "Acme Example GmbH" and application.job_title == job.title
    assert "React and TypeScript" in application.description_snapshot
    assert events(application) == [E.JOB_SAVED, E.APPLICATION_STARTED]

    with pytest.raises(ApplicationError) as exc:
        application_service.create_from_job(job.id, status=S.INTERESTED)
    assert exc.value.code == "already_tracked" and exc.value.details == {"application_id": application.id}

    # The snapshot survives when the job is deleted.
    db.session.delete(job)
    db.session.commit()
    db.session.expire_all()
    kept = db.session.get(Application, application.id)
    assert kept.job_id is None and kept.company == "Acme Example GmbH"


def test_status_change_is_recorded_and_sets_applied_date(job):
    application = application_service.create_from_job(job.id, status=S.INTERESTED)
    application_service.update(application, {"status": S.PREPARING})
    application_service.update(application, {"status": S.APPLIED})
    assert application.applied_on == date.today()
    application_service.update(application, {"status": S.RECRUITER_SCREENING})
    application_service.update(application, {"status": S.REJECTED})
    assert events(application) == [
        E.APPLICATION_STARTED,
        E.STATUS_CHANGED,
        E.APPLICATION_SUBMITTED,
        E.RECRUITER_CONTACTED,
        E.REJECTION_RECEIVED,
    ]
    last = application.events[0]
    assert (last.from_status, last.to_status) == (S.RECRUITER_SCREENING, S.REJECTED)


def test_kanban_move_keeps_columns_ordered(seeded):
    a, b, c = (
        application_service.create_manual(
            company=n, job_title="Dev", job_url=None, description=None, status=S.INTERESTED
        )
        for n in "ABC"
    )
    column = lambda s: [x.company for x in application_service.list_applications(s)]  # noqa: E731
    assert column(S.INTERESTED) == ["C", "B", "A"]  # new cards go on top
    application_service.move(a, S.INTERESTED, 0)
    assert column(S.INTERESTED) == ["A", "C", "B"]
    application_service.move(c, S.APPLIED, 0)
    application_service.move(b, S.APPLIED, 5)
    assert column(S.INTERESTED) == ["A"] and column(S.APPLIED) == ["C", "B"]
    assert [x.position for x in application_service.list_applications(S.APPLIED)] == [0, 1]
    assert [x.company for x in application_service.list_applications()] == ["A", "C", "B"]


def test_automatic_reminders_follow_the_status(seeded):
    application = application_service.create_manual(
        company="Acme", job_title="Dev", job_url=None, description=None, status=S.APPLIED
    )
    assert open_keys(application) == {"follow_up", "review"}
    follow_up = next(r for r in application.reminders if r.kind == ReminderKind.FOLLOW_UP)
    expected = datetime.combine(date.today() + timedelta(days=7), datetime.min.time()).replace(hour=9)
    assert follow_up.due_at.astimezone(ZoneInfo("Europe/Berlin")).replace(tzinfo=None) == expected

    interview = utcnow() + timedelta(days=3)
    application_service.update(application, {"status": S.TECHNICAL_INTERVIEW, "next_interview_at": interview})
    assert open_keys(application) == {"interview"}
    reminder = next(r for r in application.reminders if r.kind == ReminderKind.INTERVIEW)
    assert reminder.due_at == interview - timedelta(hours=24)
    assert E.INTERVIEW_SCHEDULED in events(application)

    application_service.update(application, {"follow_up_on": date.today() + timedelta(days=1)})
    assert open_keys(application) == {"interview", "follow_up_on"}
    application_service.update(application, {"status": S.WITHDRAWN})
    assert open_keys(application) == set()


def test_done_reminders_stay_and_settings_move_open_ones(seeded):
    application = application_service.create_manual(
        company="Acme", job_title="Dev", job_url=None, description=None, status=S.APPLIED
    )
    follow_up = next(r for r in application.reminders if r.kind == ReminderKind.FOLLOW_UP)
    application_service.update_reminder(follow_up, {"done": True})
    assert E.FOLLOWED_UP in events(application)

    settings_service.save_reminder_settings(ReminderSettings(follow_up_days=3, review_after_days=10))
    application_service.resync_all()
    review = next(r for r in application.reminders if r.kind == ReminderKind.REVIEW)
    assert review.due_at.date() == date.today() + timedelta(days=10)
    assert follow_up.done_at is not None and follow_up in application.reminders

    custom = application_service.add_reminder(application, "Call Sam", utcnow() + timedelta(hours=2))
    with pytest.raises(ApplicationError):
        application_service.delete_reminder(review)
    application_service.delete_reminder(custom)
    assert [r.title for r in application_service.list_reminders("open")] == [review.title]


def test_reminder_settings_validation():
    with pytest.raises(ValueError):
        ReminderSettings(timezone="Mars/Olympus")
    with pytest.raises(ValueError):
        ReminderSettings(follow_up_days=10, review_after_days=10)


def test_documents_are_linked_and_logged(job):
    application = application_service.create_from_job(job.id, status=S.PREPARING)
    cv = document_service.generate(job_id=job.id, doc_type=DocumentType.CV, language="en")
    letter = document_service.generate(job_id=job.id, doc_type=DocumentType.COVER_LETTER, language="en")
    assert events(application).count(E.DOCUMENTS_GENERATED) == 2

    application_service.update(application, {"cv_document_id": cv.id, "cover_letter_document_id": letter.id})
    assert application.cv_document.version == 1
    assert [e.note for e in application.events if e.event_type == E.DOCUMENTS_LINKED] == [
        "Cover letter version 1",
        "CV version 1",
    ]
    with pytest.raises(ApplicationError) as exc:
        application_service.update(application, {"cv_document_id": letter.id})
    assert exc.value.code == "invalid_document"

    other = make_job(external_id="job-2", title="Backend Developer")
    foreign = document_service.generate(job_id=other.id, doc_type=DocumentType.CV, language="en")
    with pytest.raises(ApplicationError):
        application_service.update(application, {"cv_document_id": foreign.id})


def test_manual_events(seeded):
    application = application_service.create_manual(
        company="Acme", job_title="Dev", job_url=None, description=None, status=S.APPLIED
    )
    when = datetime(2026, 12, 1, 10, tzinfo=UTC)
    event = application_service.add_event(application, E.INTERVIEW_COMPLETED, "Went well", when)
    assert event.automatic is False and event.occurred_at == when
    with pytest.raises(ApplicationError):
        application_service.add_event(application, E.STATUS_CHANGED, None, None)
    with pytest.raises(ApplicationError):
        application_service.add_event(application, E.NOTE, "later", utcnow() + timedelta(days=1))
