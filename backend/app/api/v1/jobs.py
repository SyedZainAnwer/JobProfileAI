from __future__ import annotations

from flask_openapi3 import APIBlueprint, Tag

from app.ai.ollama import LlmOutputError, LlmUnavailableError
from app.api.responses import ApiError, ok
from app.models import RunTrigger
from app.schemas.jobs import (
    AnalyzeBody,
    JobDetailOut,
    JobListQuery,
    JobPath,
    JobSummaryOut,
    OverrideBody,
    SaveBody,
    SavedJobOut,
    TrackedApplicationOut,
)
from app.schemas.matching import MatchOut
from app.schemas.sync import CollectionRunOut, SyncRequestBody
from app.services import application_service, job_service, matching_service, sync_service

bp = APIBlueprint("jobs", __name__, url_prefix="/api/v1/jobs", abp_tags=[Tag(name="jobs")])


@bp.get("", responses={200: JobSummaryOut})
def list_jobs(query: JobListQuery):
    page = job_service.list_jobs(query)
    ids = [job.id for job in page.items]
    matches = matching_service.matches_for(ids)
    saved = job_service.saved_ids(ids)
    skills = job_service.skills_for(ids)
    return ok(
        [
            JobSummaryOut.from_job(job, match=matches.get(job.id), saved=job.id in saved, skills=skills.get(job.id))
            for job in page.items
        ],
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
    job = _job(path.job_id)
    out = JobDetailOut.from_job(
        job,
        match=matching_service.get_match(job.id),
        saved=bool(job_service.saved_ids([job.id])),
        skills=job_service.skills_for([job.id]).get(job.id),
    )
    tracked = application_service.for_job(job.id)
    if tracked is not None:
        out.application = TrackedApplicationOut(id=tracked.id, status=str(tracked.status))
    return ok(out)


def _job(job_id: int):
    job = job_service.get_job(job_id)
    if job is None:
        raise ApiError(404, "not_found", "Job not found.")
    return job


def _match_out(job_id: int) -> MatchOut:
    match = matching_service.get_match(job_id)
    if match is None:
        raise ApiError(404, "not_scored", "This job has not been scored yet.")
    return MatchOut.from_match(match, matching_service.get_analysis(job_id))


@bp.get("/<int:job_id>/match", responses={200: MatchOut})
def get_match(path: JobPath):
    """Full match breakdown. Scores a job on the fly if the worker has not reached it yet."""
    job = _job(path.job_id)
    if matching_service.get_match(job.id) is None and matching_service.refresh_job(job) is None:
        raise ApiError(404, "no_profile", "Create your profile to see match scores.")
    return ok(_match_out(job.id))


@bp.post("/<int:job_id>/analyze", responses={200: MatchOut})
def analyze_job(path: JobPath, body: AnalyzeBody):
    """Use the local LLM to extract requirements and/or explain the match. Can take a minute on CPU."""
    job = _job(path.job_id)
    client = matching_service.ollama_client()
    try:
        if body.requirements:
            matching_service.analyze_with_ai(job.id, client)
        if body.explanation:
            matching_service.explain_with_ai(job.id, client)
    except matching_service.NoProfileError as exc:
        raise ApiError(409, "no_profile", str(exc)) from exc
    except LlmUnavailableError as exc:
        raise ApiError(503, "llm_unavailable", str(exc)) from exc
    except LlmOutputError as exc:
        raise ApiError(502, "llm_invalid_output", str(exc)) from exc
    finally:
        client.close()
    return ok(_match_out(job.id))


@bp.patch("/<int:job_id>/match", responses={200: MatchOut})
def override_match(path: JobPath, body: OverrideBody):
    """Set or clear your own recommendation for a job (kept when the score is recomputed)."""
    job = _job(path.job_id)
    try:
        matching_service.set_override(job.id, body.recommendation, body.note)
    except matching_service.NoProfileError as exc:
        raise ApiError(409, "no_profile", str(exc)) from exc
    return ok(_match_out(job.id))


@bp.put("/<int:job_id>/saved", responses={200: SavedJobOut})
def save_job(path: JobPath, body: SaveBody):
    saved = job_service.save_job(_job(path.job_id), body.note)
    return ok(SavedJobOut(job_id=saved.job_id, note=saved.note, saved_at=saved.saved_at))


@bp.delete("/<int:job_id>/saved")
def unsave_job(path: JobPath):
    return ok({"removed": job_service.unsave_job(_job(path.job_id))})


@bp.post("/sync", responses={202: CollectionRunOut})
def sync_jobs(body: SyncRequestBody):
    """Queue a collection run. The scheduler worker executes it; poll GET /api/v1/sync/status."""
    try:
        run, created = sync_service.request_sync(RunTrigger.MANUAL, body.sources)
    except sync_service.UnknownSourceError as exc:
        raise ApiError(422, "unknown_source", str(exc)) from exc
    return ok(CollectionRunOut.model_validate(run, from_attributes=True), meta={"created": created}, status=202)
