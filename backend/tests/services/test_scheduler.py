from datetime import timedelta

from app.extensions import db
from app.models import CollectionRun, JobSource, RunStatus, RunTrigger
from app.services import settings_service, sync_service
from app.tasks import scheduler
from app.utils.time import utcnow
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


def test_idle_logger_logs_first_and_then_at_most_every_interval(caplog):
    clock = iter([0.0, 100.0, 601.0]).__next__
    idle = scheduler.IdleLogger(interval=600, clock=clock)
    with caplog.at_level("INFO", logger="app.tasks.scheduler"):
        assert idle.maybe_log(None) is True
        assert idle.maybe_log(None) is False
        assert idle.maybe_log(None) is True
    assert caplog.messages == ["Idle: automatic sync is disabled (Settings → Job collection)"] * 2


def test_describe_next_sync():
    now = utcnow()
    assert scheduler.describe_next_sync(now - timedelta(minutes=1), now) == "next scheduled sync is due now"
    assert scheduler.describe_next_sync(now + timedelta(minutes=5, seconds=30), now).startswith(
        "next scheduled sync in 5m"
    )
    assert scheduler.describe_next_sync(now + timedelta(hours=23, minutes=7), now).startswith(
        "next scheduled sync in 23h 07m"
    )


def test_idle_tick_logs_next_sync(seeded, monkeypatch, caplog):
    scheduler.idle_logger.reset()
    db.session.add(CollectionRun(trigger=RunTrigger.SCHEDULED, status=RunStatus.SUCCESS, started_at=utcnow()))
    db.session.commit()
    with caplog.at_level("INFO", logger="app.tasks.scheduler"):
        scheduler.tick(seeded)
    assert any(m.startswith("Idle: next scheduled sync in 23h") for m in caplog.messages)
