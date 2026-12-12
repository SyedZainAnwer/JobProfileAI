from datetime import timedelta

import httpx
import pytest

from app.extensions import db
from app.models import CollectionRun, CollectionRunSource, Job, JobSource, RunStatus, RunTrigger
from app.services import settings_service, sync_service
from app.services.sync_lock import sync_lock
from app.utils.time import utcnow
from tests.conftest import arbeitnow_routes, greenhouse_routes, load_fixture


def only_arbeitnow():
    db.session.execute(db.update(JobSource).where(JobSource.key != "arbeitnow").values(enabled=False))
    db.session.commit()


def test_full_run_with_both_sources(seeded, http_factory):
    gh = db.session.execute(db.select(JobSource).filter_by(key="greenhouse")).scalar_one()
    gh.config = {"boards": ["examplecorp"]}
    db.session.commit()
    routes = {**arbeitnow_routes(), **greenhouse_routes({"examplecorp": load_fixture("greenhouse_board.json")})}

    run = sync_service.run_sync_now(RunTrigger.CLI, http_factory=http_factory(routes))

    assert run.status == RunStatus.SUCCESS
    by_key = {r.source.key: r for r in run.source_results}
    an = by_key["arbeitnow"]
    assert (an.fetched, an.created, an.filtered_out, an.invalid) == (5, 3, 1, 1)
    ghr = by_key["greenhouse"]
    assert (ghr.fetched, ghr.created, ghr.filtered_out) == (3, 2, 1)  # New York filtered out
    assert run.created == 5
    assert db.session.query(Job).count() == 5
    assert gh.last_success_at is not None


def test_second_run_creates_no_duplicates(seeded, http_factory):
    only_arbeitnow()
    sync_service.run_sync_now(RunTrigger.CLI, http_factory=http_factory(arbeitnow_routes()))
    run = sync_service.run_sync_now(RunTrigger.CLI, http_factory=http_factory(arbeitnow_routes()))
    assert (run.created, run.unchanged) == (0, 3)
    assert db.session.query(Job).count() == 3


def test_source_outage_keeps_existing_jobs(seeded, http_factory):
    only_arbeitnow()
    sync_service.run_sync_now(RunTrigger.CLI, http_factory=http_factory(arbeitnow_routes()))
    down = {"/api/job-board-api": lambda _r: httpx.Response(503)}
    run = sync_service.run_sync_now(RunTrigger.CLI, http_factory=http_factory(down))

    assert run.status == RunStatus.FAILED
    result = run.source_results[0]
    assert result.status == RunStatus.FAILED
    assert "503" in result.error_message
    assert db.session.query(Job).filter_by(is_active=True).count() == 3


def test_one_source_failing_makes_run_partial(seeded, http_factory):
    gh = db.session.execute(db.select(JobSource).filter_by(key="greenhouse")).scalar_one()
    gh.config = {"boards": ["downco"]}
    db.session.commit()
    routes = {**arbeitnow_routes(), **greenhouse_routes({"downco": 502})}
    run = sync_service.run_sync_now(RunTrigger.CLI, http_factory=http_factory(routes))
    assert run.status == RunStatus.PARTIAL
    assert run.created == 3


def test_unexpected_exception_does_not_leave_run_running(seeded, http_factory, monkeypatch):
    only_arbeitnow()

    def boom(*_a, **_k):
        raise RuntimeError("database exploded")

    monkeypatch.setattr(sync_service.dedup_service, "upsert_job", boom)
    run = sync_service.run_sync_now(RunTrigger.CLI, http_factory=http_factory(arbeitnow_routes()))
    assert run.status == RunStatus.FAILED
    assert "database exploded" in run.source_results[0].error_message


def test_request_sync_is_idempotent(seeded):
    first, created_first = sync_service.request_sync(RunTrigger.MANUAL)
    second, created_second = sync_service.request_sync(RunTrigger.MANUAL)
    assert created_first and not created_second
    assert first.id == second.id


def test_unknown_source_is_rejected(seeded):
    with pytest.raises(sync_service.UnknownSourceError):
        sync_service.request_sync(RunTrigger.MANUAL, ["linkedin"])


def test_concurrent_run_is_refused(seeded, http_factory):
    only_arbeitnow()
    run, _ = sync_service.request_sync(RunTrigger.MANUAL)
    with sync_lock() as acquired:
        assert acquired
        with pytest.raises(sync_service.SyncInProgressError):
            sync_service.execute_run(run.id, http_factory=http_factory(arbeitnow_routes()))
    assert db.session.get(CollectionRun, run.id).status == RunStatus.QUEUED


def test_stale_jobs_are_deactivated_after_successful_run(seeded, http_factory):
    only_arbeitnow()
    sync_service.run_sync_now(RunTrigger.CLI, http_factory=http_factory(arbeitnow_routes()))
    old = db.session.query(Job).first()
    old.last_seen_at = utcnow() - timedelta(days=30)
    old.external_id = "no-longer-listed"
    db.session.commit()

    run = sync_service.run_sync_now(RunTrigger.CLI, http_factory=http_factory(arbeitnow_routes()))
    assert run.deactivated == 1
    assert db.session.get(Job, old.id).is_active is False


def test_recover_interrupted_runs(seeded):
    run = CollectionRun(trigger=RunTrigger.SCHEDULED, status=RunStatus.RUNNING, started_at=utcnow())
    db.session.add(run)
    db.session.commit()
    assert sync_service.recover_interrupted_runs() == 1
    assert run.status == RunStatus.FAILED
    assert "Interrupted" in run.error_message


def test_scheduled_sync_due(seeded):
    settings = settings_service.get_collection_settings()
    assert sync_service.is_scheduled_sync_due(settings)

    db.session.add(CollectionRun(trigger=RunTrigger.SCHEDULED, status=RunStatus.SUCCESS, started_at=utcnow()))
    db.session.commit()
    assert not sync_service.is_scheduled_sync_due(settings)

    settings.auto_sync_enabled = False
    assert not sync_service.is_scheduled_sync_due(settings)


def test_failed_run_retries_within_an_hour(seeded):
    settings = settings_service.get_collection_settings()
    db.session.add(
        CollectionRun(
            trigger=RunTrigger.SCHEDULED, status=RunStatus.FAILED, started_at=utcnow() - timedelta(minutes=61)
        )
    )
    db.session.commit()
    assert sync_service.is_scheduled_sync_due(settings)


def test_progress_is_saved_while_a_source_is_running(seeded, http_factory, monkeypatch):
    only_arbeitnow()
    monkeypatch.setattr(sync_service, "COMMIT_EVERY", 2)
    snapshots: list[tuple[RunStatus, int, int]] = []
    original = sync_service._save_progress

    def spy(result, counters):
        original(result, counters)
        row = db.session.execute(db.select(CollectionRunSource).filter_by(id=result.id)).scalar_one()
        snapshots.append((row.status, row.fetched, db.session.query(Job).count()))

    monkeypatch.setattr(sync_service, "_save_progress", spy)
    run = sync_service.run_sync_now(RunTrigger.CLI, http_factory=http_factory(arbeitnow_routes()))

    # 5 listings, saved after the 2nd and 4th, including filtered and invalid ones.
    assert [(s, f) for s, f, _ in snapshots] == [(RunStatus.RUNNING, 2), (RunStatus.RUNNING, 4)]
    assert snapshots[0][2] == 2  # jobs stored so far are committed with the progress
    assert run.source_results[0].fetched == 5
    assert run.source_results[0].status == RunStatus.SUCCESS


def test_next_scheduled_sync_at(seeded):
    settings = settings_service.get_collection_settings()
    started = utcnow() - timedelta(hours=2)
    db.session.add(CollectionRun(trigger=RunTrigger.SCHEDULED, status=RunStatus.SUCCESS, started_at=started))
    db.session.commit()
    assert sync_service.next_scheduled_sync_at(settings) == started + timedelta(hours=24)

    settings.auto_sync_enabled = False
    assert sync_service.next_scheduled_sync_at(settings) is None
