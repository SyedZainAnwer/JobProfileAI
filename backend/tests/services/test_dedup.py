from app.extensions import db
from app.models import Job, JobSource
from app.normalization.models import NormalizedJob
from app.services.dedup_service import UpsertOutcome, upsert_job
from app.utils.time import utcnow


def make_job(**overrides) -> NormalizedJob:
    data = {
        "external_id": "job-1",
        "title": "Frontend Developer (m/w/d)",
        "company_name": "Example Software GmbH",
        "city": "München",
        "country": "DE",
        "description_text": "Build things with React.",
        "application_url": "https://example.test/jobs/1",
    }
    data.update(overrides)
    return NormalizedJob(**data)


def sources():
    arbeitnow = db.session.execute(db.select(JobSource).filter_by(key="arbeitnow")).scalar_one()
    greenhouse = db.session.execute(db.select(JobSource).filter_by(key="greenhouse")).scalar_one()
    return arbeitnow, greenhouse


def test_same_job_collected_twice_creates_one_row(seeded):
    arbeitnow, _ = sources()
    assert upsert_job(arbeitnow, make_job(), utcnow()) == UpsertOutcome.CREATED
    assert upsert_job(arbeitnow, make_job(), utcnow()) == UpsertOutcome.UNCHANGED
    assert db.session.query(Job).count() == 1


def test_changed_content_updates_existing_row(seeded):
    arbeitnow, _ = sources()
    upsert_job(arbeitnow, make_job(), utcnow())
    outcome = upsert_job(arbeitnow, make_job(description_text="Now with TypeScript."), utcnow())
    assert outcome == UpsertOutcome.UPDATED
    job = db.session.query(Job).one()
    assert job.description_text == "Now with TypeScript."


def test_reappearing_job_is_reactivated(seeded):
    arbeitnow, _ = sources()
    upsert_job(arbeitnow, make_job(), utcnow())
    job = db.session.query(Job).one()
    job.is_active = False
    upsert_job(arbeitnow, make_job(), utcnow())
    assert job.is_active is True


def test_cross_source_duplicate_is_flagged_not_merged(seeded):
    arbeitnow, greenhouse = sources()
    upsert_job(arbeitnow, make_job(), utcnow())
    outcome = upsert_job(
        greenhouse,
        make_job(
            external_id="board:99",
            title="Frontend Developer (all genders)",
            company_name="Example Software",
            application_url="https://other.test/99",
        ),
        utcnow(),
    )
    assert outcome == UpsertOutcome.DUPLICATE
    original, duplicate = db.session.query(Job).order_by(Job.id).all()
    assert duplicate.duplicate_of_id == original.id


def test_same_application_url_is_a_duplicate(seeded):
    arbeitnow, greenhouse = sources()
    upsert_job(arbeitnow, make_job(), utcnow())
    outcome = upsert_job(
        greenhouse, make_job(external_id="b:2", title="Something else", company_name="Other"), utcnow()
    )
    assert outcome == UpsertOutcome.DUPLICATE


def test_different_city_is_not_a_duplicate(seeded):
    arbeitnow, greenhouse = sources()
    upsert_job(arbeitnow, make_job(), utcnow())
    outcome = upsert_job(
        greenhouse, make_job(external_id="b:3", city="Berlin", application_url="https://other.test/3"), utcnow()
    )
    assert outcome == UpsertOutcome.CREATED


def test_different_title_same_company_is_not_a_duplicate(seeded):
    arbeitnow, greenhouse = sources()
    upsert_job(arbeitnow, make_job(), utcnow())
    outcome = upsert_job(
        greenhouse,
        make_job(external_id="b:4", title="Backend Developer (m/w/d)", application_url="https://other.test/4"),
        utcnow(),
    )
    assert outcome == UpsertOutcome.CREATED


def test_same_source_different_ids_are_separate_vacancies(seeded):
    arbeitnow, _ = sources()
    upsert_job(arbeitnow, make_job(), utcnow())
    outcome = upsert_job(
        arbeitnow, make_job(external_id="job-2", application_url="https://example.test/jobs/2"), utcnow()
    )
    assert outcome == UpsertOutcome.CREATED
