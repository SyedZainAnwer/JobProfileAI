"""Job collection runs ("Job Discovery Agent").

Flow: request_sync() queues a run -> the scheduler worker calls execute_run() -> each enabled
source is collected, normalised, filtered and upserted. Progress is committed in batches so an
interrupted or failing source never loses jobs that were already stored.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from dataclasses import dataclass, fields
from datetime import datetime, timedelta

from flask import current_app
from pydantic import ValidationError

from app.collectors import COLLECTORS, CollectorError, HttpClient
from app.collectors.base import BaseCollector
from app.extensions import db
from app.models import COUNTER_FIELDS, CollectionRun, CollectionRunSource, Job, JobSource, RunStatus, RunTrigger
from app.normalization.models import NormalizedJob
from app.normalization.text import fold, normalize_title
from app.services import dedup_service, settings_service
from app.services.settings_service import CollectionSettings
from app.services.sync_lock import sync_lock
from app.utils.logging import safe_error_message
from app.utils.time import utcnow

logger = logging.getLogger(__name__)

COMMIT_EVERY = 50
ACTIVE_STATUSES = (RunStatus.QUEUED, RunStatus.RUNNING)

HttpFactory = Callable[[], HttpClient]


class SyncInProgressError(Exception):
    pass


class UnknownSourceError(ValueError):
    pass


@dataclass
class Counters:
    fetched: int = 0
    created: int = 0
    updated: int = 0
    unchanged: int = 0
    duplicates: int = 0
    filtered_out: int = 0
    invalid: int = 0
    failed_requests: int = 0
    deactivated: int = 0

    def apply_to(self, target: CollectionRun | CollectionRunSource) -> None:
        for f in fields(self):
            setattr(target, f.name, getattr(self, f.name))


def default_http_factory() -> HttpClient:
    settings = current_app.extensions["jobpilot_settings"]
    return HttpClient(
        timeout=settings.http_timeout_seconds,
        max_retries=settings.http_max_retries,
        user_agent=settings.http_user_agent,
    )


# --------------------------------------------------------------------------- queueing


def get_active_run() -> CollectionRun | None:
    return (
        db.session.execute(
            db.select(CollectionRun).where(CollectionRun.status.in_(ACTIVE_STATUSES)).order_by(CollectionRun.id)
        )
        .scalars()
        .first()
    )


def request_sync(trigger: RunTrigger, source_keys: list[str] | None = None) -> tuple[CollectionRun, bool]:
    """Queue a run. Idempotent: if a run is already queued or running, return it instead."""
    if source_keys:
        known = set(db.session.execute(db.select(JobSource.key)).scalars())
        unknown = sorted(set(source_keys) - known)
        if unknown:
            raise UnknownSourceError(f"Unknown source(s): {', '.join(unknown)}")

    active = get_active_run()
    if active is not None:
        return active, False
    run = CollectionRun(
        trigger=trigger,
        status=RunStatus.QUEUED,
        requested_sources=",".join(sorted(set(source_keys))) if source_keys else None,
    )
    db.session.add(run)
    db.session.commit()
    return run, True


def run_sync_now(
    trigger: RunTrigger, source_keys: list[str] | None = None, http_factory: HttpFactory | None = None
) -> CollectionRun:
    """Queue and immediately execute a run in this process (CLI and scheduler)."""
    run, created = request_sync(trigger, source_keys)
    if not created and run.status == RunStatus.RUNNING:
        raise SyncInProgressError(f"Collection run {run.id} is already running")
    return execute_run(run.id, http_factory=http_factory)


def next_queued_run() -> CollectionRun | None:
    return (
        db.session.execute(db.select(CollectionRun).filter_by(status=RunStatus.QUEUED).order_by(CollectionRun.id))
        .scalars()
        .first()
    )


# --------------------------------------------------------------------------- execution


def execute_run(run_id: int, http_factory: HttpFactory | None = None) -> CollectionRun:
    with sync_lock() as acquired:
        if not acquired:
            raise SyncInProgressError("Another collection run holds the sync lock")
        run = db.session.get(CollectionRun, run_id)
        if run is None:
            raise ValueError(f"Collection run {run_id} does not exist")
        if run.status != RunStatus.QUEUED:
            return run  # already executed (idempotent)

        run.status = RunStatus.RUNNING
        run.started_at = utcnow()
        db.session.commit()
        logger.info("Collection run %s started (trigger=%s)", run.id, run.trigger)

        try:
            _execute(run, http_factory or default_http_factory)
        except Exception as exc:  # never leave a run stuck in 'running'
            db.session.rollback()
            logger.exception("Collection run %s crashed", run_id)
            run = db.session.get(CollectionRun, run_id)
            run.status = RunStatus.FAILED
            run.error_message = safe_error_message(exc)
            run.finished_at = utcnow()
            db.session.commit()
        return run


def _execute(run: CollectionRun, http_factory: HttpFactory) -> None:
    settings = settings_service.get_collection_settings()
    query = db.select(JobSource).filter_by(enabled=True).order_by(JobSource.id)
    if run.requested_sources:
        query = query.where(JobSource.key.in_(run.requested_sources.split(",")))
    sources = [s for s in db.session.execute(query).scalars() if s.key in COLLECTORS]

    if not sources:
        run.status = RunStatus.FAILED
        run.error_message = "No enabled job sources to collect from"
        run.finished_at = utcnow()
        db.session.commit()
        return

    results: list[CollectionRunSource] = []
    with http_factory() as http:
        for source in sources:
            results.append(_collect_source(run, source, settings, http))

    totals = Counters()
    for result in results:
        for name in COUNTER_FIELDS:
            setattr(totals, name, getattr(totals, name) + getattr(result, name))
    totals.apply_to(run)

    statuses = {r.status for r in results}
    if statuses == {RunStatus.SUCCESS}:
        run.status = RunStatus.SUCCESS
    elif statuses == {RunStatus.FAILED}:
        run.status = RunStatus.FAILED
        run.error_message = "All sources failed"
    else:
        run.status = RunStatus.PARTIAL
    run.finished_at = utcnow()
    db.session.commit()
    logger.info(
        "Collection run %s finished: %s (created=%d updated=%d duplicates=%d failed_requests=%d)",
        run.id,
        run.status,
        run.created,
        run.updated,
        run.duplicates,
        run.failed_requests,
    )


def _collect_source(
    run: CollectionRun, source: JobSource, settings: CollectionSettings, http: HttpClient
) -> CollectionRunSource:
    result = CollectionRunSource(run_id=run.id, source_id=source.id, status=RunStatus.RUNNING, started_at=utcnow())
    db.session.add(result)
    db.session.commit()

    counters = Counters()
    status = RunStatus.SUCCESS
    error: str | None = None
    collector: BaseCollector | None = None
    now = utcnow()

    try:
        collector = COLLECTORS[source.key](http, source.config)
        seen: set[str] = set()
        for raw in collector.fetch():
            counters.fetched += 1
            _process_listing(collector, source, raw, settings, now, seen, counters)
            if counters.fetched % COMMIT_EVERY == 0:
                _save_progress(result, counters)
        db.session.commit()
        if collector.stats.failed_requests:
            status = RunStatus.PARTIAL
    except CollectorError as exc:
        db.session.commit()  # keep anything stored before the failure
        status = RunStatus.PARTIAL if counters.fetched else RunStatus.FAILED
        error = safe_error_message(exc)
        logger.warning("Source %s failed: %s", source.key, error)
    except Exception as exc:
        db.session.rollback()
        status = RunStatus.FAILED
        error = safe_error_message(exc)
        logger.exception("Unexpected error while collecting %s", source.key)

    if collector is not None:
        counters.failed_requests = collector.stats.failed_requests
        if collector.stats.errors and not error:
            error = "; ".join(collector.stats.errors)

    if status == RunStatus.SUCCESS:
        counters.deactivated = _deactivate_stale(source, settings.inactive_after_days)
        source = db.session.get(JobSource, source.id)
        source.last_success_at = utcnow()

    result = db.session.get(CollectionRunSource, result.id)
    counters.apply_to(result)
    result.status = status
    result.error_message = error[:500] if error else None
    result.finished_at = utcnow()
    db.session.commit()
    logger.info(
        "Source %s finished: %s (fetched=%d created=%d updated=%d unchanged=%d duplicates=%d filtered=%d "
        "invalid=%d failed_requests=%d)",
        source.key,
        status,
        counters.fetched,
        counters.created,
        counters.updated,
        counters.unchanged,
        counters.duplicates,
        counters.filtered_out,
        counters.invalid,
        counters.failed_requests,
    )
    return result


def _process_listing(
    collector: BaseCollector,
    source: JobSource,
    raw: dict,
    settings: CollectionSettings,
    now: datetime,
    seen: set[str],
    counters: Counters,
) -> None:
    """Normalise, filter and store one raw listing, updating the counters."""
    try:
        job = collector.normalize(raw)
    except (ValidationError, ValueError, TypeError, KeyError) as exc:
        counters.invalid += 1
        logger.warning("Skipped invalid listing from %s: %s", source.key, type(exc).__name__)
        return
    if job.external_id in seen:
        counters.duplicates += 1
        return
    seen.add(job.external_id)
    if not is_relevant(job, settings, require_known_country=collector.requires_known_country):
        counters.filtered_out += 1
        return
    outcome = dedup_service.upsert_job(source, job, now)
    setattr(counters, outcome.value, getattr(counters, outcome.value) + 1)


def _save_progress(result: CollectionRunSource, counters: Counters) -> None:
    """Commit stored jobs and the counters so far, so the UI can show progress of a running source."""
    counters.apply_to(result)
    db.session.commit()


def _deactivate_stale(source: JobSource, inactive_after_days: int) -> int:
    """Mark jobs not seen for N days as inactive. Only called after a fully successful source run."""
    cutoff = utcnow() - timedelta(days=inactive_after_days)
    stale = (
        db.session.execute(
            db.select(Job).where(Job.source_id == source.id, Job.is_active.is_(True), Job.last_seen_at < cutoff)
        )
        .scalars()
        .all()
    )
    for job in stale:
        job.is_active = False
    return len(stale)


def is_relevant(job: NormalizedJob, settings: CollectionSettings, *, require_known_country: bool = False) -> bool:
    """Collection-time filter: target role keywords and country. Ranking happens later (Phase 2)."""
    title = normalize_title(job.title)
    if settings.target_keywords and not any(fold(k) in title for k in settings.target_keywords):
        return False
    if any(fold(k) in title for k in settings.exclude_keywords):
        return False
    if job.country is None:
        return settings.include_unknown_country and not require_known_country
    return not settings.countries or job.country in settings.countries


def recover_interrupted_runs() -> int:
    """Mark runs left in 'running' by a crashed process as failed. Safe only while holding the lock."""
    with sync_lock() as acquired:
        if not acquired:
            return 0
        stuck = db.session.execute(db.select(CollectionRun).filter_by(status=RunStatus.RUNNING)).scalars().all()
        for run in stuck:
            run.status = RunStatus.FAILED
            run.error_message = "Interrupted: the worker stopped before the run finished"
            run.finished_at = utcnow()
            for result in run.source_results:
                if result.status == RunStatus.RUNNING:
                    result.status = RunStatus.FAILED
                    result.error_message = "Interrupted"
                    result.finished_at = utcnow()
        db.session.commit()
        return len(stuck)


def last_run(statuses: tuple[RunStatus, ...] | None = None) -> CollectionRun | None:
    query = db.select(CollectionRun).order_by(CollectionRun.id.desc())
    if statuses:
        query = query.where(CollectionRun.status.in_(statuses))
    return db.session.execute(query).scalars().first()


def list_runs(limit: int = 20) -> list[CollectionRun]:
    return list(db.session.execute(db.select(CollectionRun).order_by(CollectionRun.id.desc()).limit(limit)).scalars())


def next_scheduled_sync_at(settings: CollectionSettings) -> datetime | None:
    """When the next automatic run is due (may be in the past = due now). None if auto-sync is off."""
    if not settings.auto_sync_enabled:
        return None
    latest = (
        db.session.execute(
            db.select(CollectionRun)
            .where(CollectionRun.started_at.is_not(None))
            .order_by(CollectionRun.started_at.desc())
        )
        .scalars()
        .first()
    )
    if latest is None:
        return utcnow()
    interval = timedelta(hours=settings.interval_hours)
    if latest.status == RunStatus.FAILED:
        interval = min(interval, timedelta(hours=1))  # retry failed runs sooner
    return latest.started_at + interval


def is_scheduled_sync_due(settings: CollectionSettings) -> bool:
    next_at = next_scheduled_sync_at(settings)
    return next_at is not None and utcnow() >= next_at
