from __future__ import annotations

from flask_openapi3 import APIBlueprint, Tag

from app.ai.ollama import LlmOutputError, LlmUnavailableError
from app.api.responses import ApiError, ok
from app.models import Application, InterviewPrep
from app.schemas.applications import ApplicationPath
from app.schemas.interview import InterviewPrepOut, PrepGenerateBody, PrepNotesBody
from app.services import application_service, interview_service, matching_service, profile_service
from app.services.application_service import ApplicationError

bp = APIBlueprint("interview", __name__, url_prefix="/api/v1", abp_tags=[Tag(name="interview preparation")])
PATH = "/applications/<int:application_id>/interview-prep"


def _application(application_id: int) -> Application:
    try:
        return application_service.get_application(application_id)
    except ApplicationError as exc:
        raise ApiError(exc.status, exc.code, exc.message, exc.details) from exc


def _out(prep: InterviewPrep) -> InterviewPrepOut:
    profile = profile_service.get_profile()
    return InterviewPrepOut(
        application_id=prep.application_id,
        content=interview_service.content_of(prep),
        notes=prep.notes or {},
        warnings=prep.warnings or [],
        method=prep.method,
        model=prep.model,
        generated_at=prep.generated_at,
        profile_changed=profile is not None and profile_service.signature(profile) != prep.profile_signature,
    )


@bp.get(PATH, responses={200: InterviewPrepOut})
def get_prep(path: ApplicationPath):
    """The application's interview preparation, or `null` if none was built yet."""
    prep = interview_service.get(_application(path.application_id))
    return ok(_out(prep) if prep else None)


@bp.post(PATH, responses={200: InterviewPrepOut})
def build_prep(path: ApplicationPath, body: PrepGenerateBody):
    """Build or rebuild from the job and your profile. Your notes are kept for questions that still exist."""
    application = _application(path.application_id)
    client = matching_service.ollama_client() if body.use_ai else None
    try:
        prep = interview_service.generate(application, client=client)
    except ApplicationError as exc:
        raise ApiError(exc.status, exc.code, exc.message, exc.details) from exc
    except LlmUnavailableError as exc:
        raise ApiError(503, "llm_unavailable", str(exc)) from exc
    except LlmOutputError as exc:
        raise ApiError(502, "llm_invalid_output", str(exc)) from exc
    return ok(_out(prep))


@bp.patch(f"{PATH}/notes", responses={200: InterviewPrepOut})
def save_notes(path: ApplicationPath, body: PrepNotesBody):
    prep = interview_service.get(_application(path.application_id))
    if prep is None:
        raise ApiError(404, "not_found", "Build the interview preparation first.")
    try:
        prep = interview_service.save_notes(prep, body.notes)
    except ApplicationError as exc:
        raise ApiError(exc.status, exc.code, exc.message, exc.details) from exc
    return ok(_out(prep))
