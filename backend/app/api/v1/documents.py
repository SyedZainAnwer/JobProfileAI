from __future__ import annotations

from flask import current_app, send_file
from flask_openapi3 import APIBlueprint, Tag

from app.ai.ollama import LlmOutputError, LlmUnavailableError
from app.api.responses import ApiError, ok
from app.models import ApplicationDocument
from app.schemas.documents import (
    ApprovalBody,
    DocumentJobRef,
    DocumentListQuery,
    DocumentOut,
    DocumentPath,
    DocumentSummaryOut,
    EditBody,
    ExportQuery,
    GenerateBody,
    TemplateOut,
)
from app.services import document_service, matching_service, profile_service
from app.studio.templates import TEMPLATES

bp = APIBlueprint("documents", __name__, url_prefix="/api/v1/documents", abp_tags=[Tag(name="documents")])


def _summary(document: ApplicationDocument) -> DocumentSummaryOut:
    return DocumentSummaryOut.model_validate(
        {
            **{k: getattr(document, k) for k in DocumentSummaryOut.model_fields if k != "job"},
            "job": DocumentJobRef(id=document.job.id, title=document.job.title, company_name=document.job.company_name),
        }
    )


def _detail(document: ApplicationDocument) -> DocumentOut:
    profile = profile_service.get_profile()
    return DocumentOut(
        **_summary(document).model_dump(),
        content=document.content,
        warnings=document.warnings,
        placeholders=document_service.open_placeholders(document),
        exported=sorted(document.files),
        profile_changed=profile is not None and profile_service.signature(profile) != document.profile_signature,
    )


def _document(document_id: int) -> ApplicationDocument:
    try:
        return document_service.get_document(document_id)
    except document_service.DocumentError as exc:
        raise ApiError(exc.status, exc.code, exc.message) from exc


@bp.get("/templates", responses={200: TemplateOut})
def list_templates():
    return ok([TemplateOut(key=t.key, label=t.label, description=t.description) for t in TEMPLATES.values()])


@bp.get("", responses={200: DocumentSummaryOut})
def list_documents(query: DocumentListQuery):
    """All versions, newest first. Filter by job and type."""
    return ok([_summary(d) for d in document_service.list_documents(query.job_id, query.type)])


@bp.post("/generate", responses={201: DocumentOut})
def generate(body: GenerateBody):
    """Create a new version from your profile. Previous versions are kept. With use_ai this can take a minute."""
    client = matching_service.ollama_client() if body.use_ai else None
    try:
        document = document_service.generate(
            job_id=body.job_id, doc_type=body.type, language=body.language, template=body.template, client=client
        )
    except document_service.DocumentError as exc:
        raise ApiError(exc.status, exc.code, exc.message) from exc
    except LlmUnavailableError as exc:
        raise ApiError(503, "llm_unavailable", str(exc)) from exc
    except LlmOutputError as exc:
        raise ApiError(502, "llm_invalid_output", str(exc)) from exc
    finally:
        if client is not None:
            client.close()
    return ok(_detail(document), status=201)


@bp.get("/<int:document_id>", responses={200: DocumentOut})
def get_document(path: DocumentPath):
    return ok(_detail(_document(path.document_id)))


@bp.post("/<int:document_id>/versions", responses={201: DocumentOut})
def save_version(path: DocumentPath, body: EditBody):
    """Save edited content as a new version. The version you edited stays unchanged."""
    try:
        document = document_service.save_edit(_document(path.document_id), body.content)
    except document_service.DocumentError as exc:
        raise ApiError(exc.status, exc.code, exc.message) from exc
    return ok(_detail(document), status=201)


@bp.put("/<int:document_id>/approval", responses={200: DocumentOut})
def set_approval(path: DocumentPath, body: ApprovalBody):
    """Mark a version as reviewed and ready. Nothing is sent: you submit applications yourself."""
    try:
        document = document_service.set_approval(_document(path.document_id), body.approved)
    except document_service.DocumentError as exc:
        raise ApiError(exc.status, exc.code, exc.message) from exc
    return ok(_detail(document))


@bp.get("/<int:document_id>/export")
def export_document(path: DocumentPath, query: ExportQuery):
    document = _document(path.document_id)
    settings = current_app.extensions["jobpilot_settings"]
    try:
        file_path, name, mimetype = document_service.export_file(document, query.format, settings.data_dir)
    except document_service.DocumentError as exc:
        raise ApiError(exc.status, exc.code, exc.message) from exc
    response = send_file(file_path, mimetype=mimetype, as_attachment=True, download_name=name)
    response.headers["Cache-Control"] = "no-store"
    return response
