from app.extensions import db
from app.models import CollectionRun, JobSource, RunStatus, RunTrigger
from app.services import settings_service, sync_service
from app.tasks import scheduler
from tests.conftest import arbeitnow_routes, make_http


def test_tick_executes_queued_run_and_records_heartbeat(seeded, monkeypatch):
    db.session.execute(db.update(JobSource).where(JobSource.key != "arbeitnow").values(enabled=False))
    db.session.commit()
    monkeypatch.setattr(sync_service, "default_http_factory", lambda: make_http(arbeitnow_routes()))
    run, _ = sync_service.request_sync(RunTrigger.MANUAL)

    scheduler.tick(seeded)

    run = db.session.get(CollectionRun, run.id)
    assert run.status == RunStatus.SUCCESS
    assert settings_service.last_heartbeat() is not None


def test_tick_starts_scheduled_run_when_due(seeded, monkeypatch):
    db.session.execute(db.update(JobSource).where(JobSource.key != "arbeitnow").values(enabled=False))
    db.session.commit()
    monkeypatch.setattr(sync_service, "default_http_factory", lambda: make_http(arbeitnow_routes()))

    scheduler.tick(seeded)

    runs = db.session.query(CollectionRun).all()
    assert [(r.trigger, r.status) for r in runs] == [(RunTrigger.SCHEDULED, RunStatus.SUCCESS)]


def test_tick_survives_errors(seeded, monkeypatch):
    def broken():
        raise RuntimeError("boom")

    monkeypatch.setattr(sync_service, "next_queued_run", broken)
    scheduler.tick(seeded)  # must not raise
