"""Scheduler worker process (`flask scheduler run`).

Runs separately from the web server, so collection never blocks HTTP requests and never runs
twice because of multiple web workers. One APScheduler job ("tick") runs every N seconds:

1. write a heartbeat (the UI shows whether the worker is online),
2. execute the oldest queued run (e.g. from "Sync jobs now"),
3. otherwise start a scheduled run when one is due.

Overlap is impossible: the tick has max_instances=1 and runs take the database sync lock.
"""

from __future__ import annotations

import logging

from apscheduler.schedulers.blocking import BlockingScheduler
from flask import Flask

from app.extensions import db
from app.models import RunTrigger
from app.services import seed_service, settings_service, sync_service

logger = logging.getLogger(__name__)


def tick(app: Flask) -> None:
    with app.app_context():
        try:
            settings_service.record_heartbeat()
            queued = sync_service.next_queued_run()
            if queued is not None:
                sync_service.execute_run(queued.id)
                return
            settings = settings_service.get_collection_settings()
            if sync_service.is_scheduled_sync_due(settings):
                sync_service.run_sync_now(RunTrigger.SCHEDULED)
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
