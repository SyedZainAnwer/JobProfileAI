from __future__ import annotations

from flask_openapi3 import APIBlueprint, Tag

from app.api.responses import ApiError, ok
from app.models import RunTrigger
from app.schemas.jobs import JobDetailOut, JobListQuery, JobPath, JobSummaryOut
from app.schemas.sync import CollectionRunOut, SyncRequestBody
from app.services import job_service, sync_service

bp = APIBlueprint("jobs", __name__, url_prefix="/api/v1/jobs", abp_tags=[Tag(name="jobs")])


@bp.get("", responses={200: JobSummaryOut})
def list_jobs(query: JobListQuery):
    page = job_service.list_jobs(query)
    return ok(
        [JobSummaryOut.from_job(job) for job in page.items],
        meta={
            "page": page.page,
            "page_size": page.page_size,
            "total": page.total,
            "total_pages": page.total_pages,
        },
    )


@bp.get("/facets")
def job_facets():
    return ok(job_service.facets())


@bp.get("/<int:job_id>", responses={200: JobDetailOut})
def get_job(path: JobPath):
    job = job_service.get_job(path.job_id)
    if job is None:
        raise ApiError(404, "not_found", "Job not found.")
    return ok(JobDetailOut.from_job(job))


@bp.post("/sync", responses={202: CollectionRunOut})
def sync_jobs(body: SyncRequestBody):
    """Queue a collection run. The scheduler worker executes it; poll GET /api/v1/sync/status."""
    try:
        run, created = sync_service.request_sync(RunTrigger.MANUAL, body.sources)
    except sync_service.UnknownSourceError as exc:
        raise ApiError(422, "unknown_source", str(exc)) from exc
    return ok(CollectionRunOut.model_validate(run, from_attributes=True), meta={"created": created}, status=202)
