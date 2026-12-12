"""Scheduler worker process (`flask scheduler run`).

Runs separately from the web server, so collection never blocks HTTP requests and never runs
twice because of multiple web workers. One APScheduler job ("tick") runs every N seconds:

1. write a heartbeat (the UI shows whether the worker is online),
2. execute the oldest queued run (e.g. from "Sync jobs now"),
3. otherwise start a scheduled run when one is due,
4. otherwise score jobs whose match is missing or outdated (a batch per tick),
5. otherwise log an "idle" status line (at most every IDLE_LOG_INTERVAL).

Overlap is impossible: the tick has max_instances=1 and runs take the database sync lock.
"""

from __future__ import annotations

import logging
import time
from datetime import datetime, timedelta

from apscheduler.schedulers.blocking import BlockingScheduler
from flask import Flask

from app.extensions import db
from app.models import RunTrigger
from app.services import matching_service, seed_service, settings_service, sync_service
from app.utils.time import utcnow

logger = logging.getLogger(__name__)

IDLE_LOG_INTERVAL_SECONDS = 600


class IdleLogger:
    """Logs the idle status on the first idle tick and then at most every `interval` seconds."""

    def __init__(self, interval: float = IDLE_LOG_INTERVAL_SECONDS, clock=time.monotonic) -> None:
        self.interval = interval
        self.clock = clock
        self._last: float | None = None

    def reset(self) -> None:
        """Call after doing work, so the next idle tick is reported immediately."""
        self._last = None

    def maybe_log(self, next_at: datetime | None) -> bool:
        now = self.clock()
        if self._last is not None and now - self._last < self.interval:
            return False
        self._last = now
        logger.info("Idle: %s", describe_next_sync(next_at))
        return True


def describe_next_sync(next_at: datetime | None, now: datetime | None = None) -> str:
    if next_at is None:
        return "automatic sync is disabled (Settings → Job collection)"
    remaining = next_at - (now or utcnow())
    if remaining <= timedelta(0):
        return "next scheduled sync is due now"
    minutes = int(remaining.total_seconds() // 60)
    hours, minutes = divmod(minutes, 60)
    text = f"{hours}h {minutes:02d}m" if hours else f"{minutes}m"
    return f"next scheduled sync in {text} (at {next_at:%Y-%m-%d %H:%M} UTC)"


idle_logger = IdleLogger()


def tick(app: Flask) -> None:
    with app.app_context():
        try:
            settings_service.record_heartbeat()
            queued = sync_service.next_queued_run()
            if queued is not None:
                logger.info("Picked up queued collection run %s (%s)", queued.id, queued.trigger)
                sync_service.execute_run(queued.id)
                idle_logger.reset()
                return
            settings = settings_service.get_collection_settings()
            if sync_service.is_scheduled_sync_due(settings):
                logger.info("Starting scheduled collection run")
                sync_service.run_sync_now(RunTrigger.SCHEDULED)
                idle_logger.reset()
                return
            scored = matching_service.refresh_stale()
            if scored:
                logger.info("Scored %d job(s) against your profile", scored)
                idle_logger.reset()
                return
            idle_logger.maybe_log(sync_service.next_scheduled_sync_at(settings))
        except sync_service.SyncInProgressError:
            logger.info("Skipped tick: another collection run is in progress")
        except Exception:
            logger.exception("Scheduler tick failed")
        finally:
            db.session.remove()


def run_scheduler(app: Flask) -> None:
    with app.app_context():
        seed_service.seed_defaults()
        recovered = sync_service.recover_interrupted_runs()
        if recovered:
            logger.warning("Marked %d interrupted collection run(s) as failed", recovered)
        db.session.remove()

    interval = app.extensions["jobpilot_settings"].scheduler_tick_seconds
    scheduler = BlockingScheduler(timezone="UTC")
    scheduler.add_job(tick, "interval", seconds=interval, args=[app], id="tick", max_instances=1, coalesce=True)
    logger.info("Scheduler started (tick every %ss)", interval)
    tick(app)  # run immediately on start-up
    try:
        scheduler.start()
    except (KeyboardInterrupt, SystemExit):
        logger.info("Scheduler stopped")
