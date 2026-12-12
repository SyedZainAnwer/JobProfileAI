from __future__ import annotations

from datetime import timedelta

from flask import current_app
from flask_openapi3 import APIBlueprint, Tag

from app.api.responses import ok
from app.models import CollectionRun, RunStatus
from app.schemas.sync import CollectionRunOut, RunsQuery, SyncStatusOut, WorkerStatusOut
from app.services import settings_service, sync_service
from app.utils.time import utcnow

bp = APIBlueprint("sync", __name__, url_prefix="/api/v1/sync", abp_tags=[Tag(name="sync")])


def _run_out(run: CollectionRun | None) -> CollectionRunOut | None:
    return CollectionRunOut.model_validate(run, from_attributes=True) if run else None


@bp.get("/status", responses={200: SyncStatusOut})
def sync_status():
    stale_after = current_app.extensions["jobpilot_settings"].scheduler_heartbeat_stale_seconds
    heartbeat = settings_service.last_heartbeat()
    online = heartbeat is not None and utcnow() - heartbeat <= timedelta(seconds=stale_after)
    return ok(
        SyncStatusOut(
            active_run=_run_out(sync_service.get_active_run()),
            latest_run=_run_out(sync_service.last_run((RunStatus.SUCCESS, RunStatus.PARTIAL, RunStatus.FAILED))),
            last_successful_run=_run_out(sync_service.last_run((RunStatus.SUCCESS, RunStatus.PARTIAL))),
            worker=WorkerStatusOut(online=online, last_heartbeat_at=heartbeat),
            next_scheduled_sync_at=sync_service.next_scheduled_sync_at(settings_service.get_collection_settings()),
        )
    )


@bp.get("/runs", responses={200: CollectionRunOut})
def list_runs(query: RunsQuery):
    return ok([_run_out(run) for run in sync_service.list_runs(query.limit)])
