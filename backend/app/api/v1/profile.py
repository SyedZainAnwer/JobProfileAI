from __future__ import annotations

from flask import current_app, request, send_file
from flask_openapi3 import APIBlueprint, FileStorage, Tag
from pydantic import BaseModel

from app.api.responses import ApiError, ok
from app.api.security import current_user
from app.extensions import db
from app.models import CvDocument
from app.schemas.profile import (
    CvDocumentDetailOut,
    CvDocumentOut,
    CvPath,
    CvSuggestions,
    CvUploadOut,
    ProfileIn,
    ProfileOut,
)
from app.services import cv_service, profile_service

bp = APIBlueprint("profile", __name__, url_prefix="/api/v1/profile", abp_tags=[Tag(name="profile")])


class CvUploadForm(BaseModel):
    file: FileStorage


@bp.before_request
def _upload_limit():
    # The global request limit is 1 MB; CV uploads may be larger.
    if request.endpoint == "profile.upload_cv":
        request.max_content_length = current_app.extensions["jobpilot_settings"].cv_max_bytes + 64 * 1024


def _profile_or_404():
    profile = profile_service.get_profile()
    if profile is None:
        raise ApiError(404, "no_profile", "Create your profile first.")
    return profile


@bp.get("", responses={200: ProfileOut})
def get_profile():
    """The candidate profile, or `null` if none exists yet."""
    profile = profile_service.get_profile()
    return ok(profile_service.to_schema(profile) if profile else None)


@bp.put("", responses={200: ProfileOut})
def put_profile(body: ProfileIn):
    """Replace the whole profile. Matches are recomputed by the worker."""
    user = current_user()
    profile = profile_service.replace_profile(body, user_id=user.id if user else None)
    return ok(profile_service.to_schema(profile))


@bp.get("/cv", responses={200: CvDocumentOut})
def list_cvs():
    profile = profile_service.get_profile()
    documents = cv_service.profile_documents(profile) if profile else []
    return ok([CvDocumentOut.model_validate(d) for d in documents])


@bp.post("/cv", responses={201: CvUploadOut})
def upload_cv(form: CvUploadForm):
    """Upload a PDF CV. Text is extracted; suggested skills/languages are returned, nothing is added automatically."""
    profile = _profile_or_404()
    settings = current_app.extensions["jobpilot_settings"]
    content = form.file.read(settings.cv_max_bytes + 1)
    try:
        document, suggestions = cv_service.store_cv(
            profile,
            filename=form.file.filename,
            content=content,
            data_dir=settings.data_dir,
            max_bytes=settings.cv_max_bytes,
        )
    except cv_service.CvError as exc:
        raise ApiError(422, exc.code, exc.message) from exc
    return ok(
        CvUploadOut(
            document=CvDocumentDetailOut.model_validate(document),
            suggestions=CvSuggestions(skills=suggestions.skills, languages=suggestions.languages),
        ),
        status=201,
    )


def _document(document_id: int) -> CvDocument:
    profile = _profile_or_404()
    document = db.session.get(CvDocument, document_id)
    if document is None or document.profile_id != profile.id:
        raise ApiError(404, "not_found", "Document not found.")
    return document


@bp.get("/cv/<int:document_id>", responses={200: CvDocumentDetailOut})
def get_cv(path: CvPath):
    return ok(CvDocumentDetailOut.model_validate(_document(path.document_id)))


@bp.get("/cv/<int:document_id>/file")
def download_cv(path: CvPath):
    document = _document(path.document_id)
    settings = current_app.extensions["jobpilot_settings"]
    file_path = cv_service.file_path(document, settings.data_dir)
    if not file_path.is_file():
        raise ApiError(404, "file_missing", "The stored file is missing.")
    response = send_file(
        file_path, mimetype="application/pdf", as_attachment=True, download_name=document.original_filename
    )
    response.headers["Cache-Control"] = "no-store"
    return response


@bp.delete("/cv/<int:document_id>")
def delete_cv(path: CvPath):
    document = _document(path.document_id)
    cv_service.delete_document(document, current_app.extensions["jobpilot_settings"].data_dir)
    return ok({"deleted": True})
