from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import RunStatus, RunTrigger
from app.schemas.jobs import SourceRef


class SyncRequestBody(BaseModel):
    sources: list[str] | None = Field(default=None, max_length=20)


class RunsQuery(BaseModel):
    limit: int = Field(default=20, ge=1, le=100)


class CountersOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    fetched: int
    created: int
    updated: int
    unchanged: int
    duplicates: int
    filtered_out: int
    invalid: int
    failed_requests: int
    deactivated: int


class RunSourceOut(CountersOut):
    status: RunStatus
    error_message: str | None
    started_at: datetime | None
    finished_at: datetime | None
    source: SourceRef


class CollectionRunOut(CountersOut):
    id: int
    trigger: RunTrigger
    status: RunStatus
    requested_sources: str | None
    error_message: str | None
    created_at: datetime
    started_at: datetime | None
    finished_at: datetime | None
    source_results: list[RunSourceOut]


class WorkerStatusOut(BaseModel):
    online: bool
    last_heartbeat_at: datetime | None


class SyncStatusOut(BaseModel):
    active_run: CollectionRunOut | None
    latest_run: CollectionRunOut | None
    last_successful_run: CollectionRunOut | None
    worker: WorkerStatusOut
    next_scheduled_sync_at: datetime | None = Field(
        description="When the worker starts the next automatic run (past = due now); null if auto-sync is off."
    )


class SourcePath(BaseModel):
    key: str = Field(min_length=1, max_length=50, pattern=r"^[a-z0-9_-]+$")


class SourceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    key: str
    name: str
    enabled: bool
    config: dict[str, Any]
    last_success_at: datetime | None
    supported: bool = True


class SourceUpdateBody(BaseModel):
    enabled: bool | None = None
    config: dict[str, Any] | None = None
