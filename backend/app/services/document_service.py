"""Application documents: generate, version, edit, approve and export.

Rules:
- Content comes from the candidate profile only (see app/studio/builder.py); the LLM is optional and fact-checked.
- Versions are immutable. Generating again or saving an edit inserts the next version; nothing is overwritten.
- Approval is a note for the user ("ready to send"). Nothing is ever submitted or e-mailed.
"""

from __future__ import annotations

import logging
import secrets
from datetime import date
from pathlib import Path
from typing import Any

from pydantic import ValidationError
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError

from app.ai.ollama import OllamaClient
from app.extensions import db
from app.matching.requirements import JobRequirements
from app.models import AnalysisMethod, ApplicationDocument, CandidateProfile, DocumentSource, DocumentType, Job
from app.services import application_service, matching_service, profile_service
from app.studio import ai, builder, export
from app.studio.content import CONTENT_ADAPTER, placeholders
from app.studio.templates import TEMPLATES, suggest_template
from app.utils.time import utcnow

logger = logging.getLogger(__name__)

CONTENT_KIND = {DocumentType.CV: "cv", DocumentType.COVER_LETTER: "cover_letter", DocumentType.ANSWERS: "answers"}
MIME = {
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "pdf": "application/pdf",
}


class DocumentError(Exception):
    def __init__(self, status: int, code: str, message: str) -> None:
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message


def documents_dir(data_dir: Path) -> Path:
    path = data_dir / "documents"
    path.mkdir(parents=True, exist_ok=True)
    return path


def list_documents(job_id: int | None = None, doc_type: DocumentType | None = None) -> list[ApplicationDocument]:
    query = db.select(ApplicationDocument)
    if job_id is not None:
        query = query.filter_by(job_id=job_id)
    if doc_type is not None:
        query = query.filter_by(doc_type=doc_type)
    query = query.order_by(ApplicationDocument.created_at.desc(), ApplicationDocument.id.desc())
    return list(db.session.execute(query).scalars())


def get_document(document_id: int) -> ApplicationDocument:
    document = db.session.get(ApplicationDocument, document_id)
    if document is None:
        raise DocumentError(404, "not_found", "Document not found.")
    return document


def _next_version(job_id: int, doc_type: DocumentType) -> int:
    current = db.session.execute(
        db.select(func.max(ApplicationDocument.version)).filter_by(job_id=job_id, doc_type=doc_type)
    ).scalar()
    return (current or 0) + 1


def _insert(**fields: Any) -> ApplicationDocument:
    """Insert with the next version number; retry once if a concurrent request took it."""
    for attempt in range(2):
        document = ApplicationDocument(
            version=_next_version(fields["job_id"], fields["doc_type"]), created_at=utcnow(), files={}, **fields
        )
        db.session.add(document)
        try:
            db.session.commit()
            return document
        except IntegrityError:
            db.session.rollback()
            if attempt:
                raise
    raise AssertionError("unreachable")


def _with_placeholder_note(warnings: list[str], content) -> list[str]:
    open_items = placeholders(content)
    if open_items:
        return [*warnings, f"{len(open_items)} placeholder(s) in [brackets] still need your input."]
    return warnings


def _context(job_id: int) -> tuple[Job, CandidateProfile, builder.JobContext]:
    job = db.session.get(Job, job_id)
    if job is None:
        raise DocumentError(404, "not_found", "Job not found.")
    profile = profile_service.get_profile()
    if profile is None:
        raise DocumentError(409, "no_profile", "Create your profile first.")
    analysis = matching_service.ensure_analysis(job)
    requirements = JobRequirements.model_validate(analysis.requirements)
    return job, profile, builder.job_context(job, requirements)


def generate(
    *,
    job_id: int,
    doc_type: DocumentType,
    language: str,
    template: str | None = None,
    client: OllamaClient | None = None,
    today: date | None = None,
) -> ApplicationDocument:
    """Build a new version from the profile. With `client`, prose is refined by the local LLM and fact-checked."""
    today = today or date.today()
    job, profile, ctx = _context(job_id)
    if doc_type == DocumentType.CV:
        template = template or suggest_template(job.title)
        if template not in TEMPLATES:
            raise DocumentError(422, "unknown_template", f"Unknown template {template!r}.")
        draft = builder.build_cv(profile, ctx, template_key=template, lang=language)
    elif doc_type == DocumentType.COVER_LETTER:
        template = None
        draft = builder.build_cover_letter(profile, ctx, lang=language, today=today)
    else:
        template = None
        draft = builder.build_answers(profile, ctx, lang=language)

    method, model = AnalysisMethod.RULES, None
    if client is not None:
        draft = ai.refine(client, draft, profile, ctx, lang=language, today=today)
        method, model = AnalysisMethod.LLM, client.model

    document = _insert(
        job_id=job.id,
        doc_type=doc_type,
        language=language,
        template=template,
        source=DocumentSource.GENERATED,
        method=method,
        model=model,
        parent_id=None,
        content=draft.content.model_dump(mode="json"),
        warnings=_with_placeholder_note(draft.warnings, draft.content),
        profile_signature=profile_service.signature(profile),
    )
    logger.info("Generated %s v%d for job %s (%s)", doc_type, document.version, job.id, method)
    application_service.on_document_generated(document)
    return document


def save_edit(document: ApplicationDocument, content: dict[str, Any]) -> ApplicationDocument:
    """Store edited content as a new version (the edited version stays unchanged)."""
    try:
        parsed = CONTENT_ADAPTER.validate_python(content)
    except ValidationError as exc:
        details = [
            {"loc": [str(p) for p in e["loc"]], "msg": e["msg"]}
            for e in exc.errors(include_url=False, include_input=False, include_context=False)
        ]
        raise DocumentError(422, "invalid_content", f"The document content is invalid: {details[0]['msg']}") from exc
    if parsed.kind != CONTENT_KIND[document.doc_type]:
        raise DocumentError(422, "invalid_content", "The content does not match the document type.")
    dumped = parsed.model_dump(mode="json")
    if dumped == document.content:
        raise DocumentError(409, "no_changes", "Nothing changed compared with this version.")
    profile = profile_service.get_profile()
    return _insert(
        job_id=document.job_id,
        doc_type=document.doc_type,
        language=document.language,
        template=document.template,
        source=DocumentSource.EDITED,
        method=document.method,
        model=document.model,
        parent_id=document.id,
        content=dumped,
        warnings=_with_placeholder_note([], parsed),
        profile_signature=profile_service.signature(profile) if profile else document.profile_signature,
    )


def open_placeholders(document: ApplicationDocument) -> list[str]:
    return placeholders(CONTENT_ADAPTER.validate_python(document.content))


def set_approval(document: ApplicationDocument, approved: bool) -> ApplicationDocument:
    """Mark a version as reviewed by you. Only metadata changes; the content stays as it was."""
    if approved:
        open_items = open_placeholders(document)
        if open_items:
            raise DocumentError(
                409, "placeholders_left", "Fill in the placeholders first: " + ", ".join(open_items[:5])
            )
        document.approved_at = document.approved_at or utcnow()
    else:
        document.approved_at = None
    db.session.commit()
    return document


def export_file(document: ApplicationDocument, fmt: str, data_dir: Path) -> tuple[Path, str, str]:
    """(path, download name, mimetype). Files are rendered once per version and kept (content is immutable)."""
    if fmt not in MIME:
        raise DocumentError(422, "unknown_format", "Format must be docx or pdf.")
    base = documents_dir(data_dir).resolve()
    stored = document.files.get(fmt)
    path = (base / stored).resolve() if stored else None
    if path is None or path.parent != base or not path.is_file():
        content = CONTENT_ADAPTER.validate_python(document.content)
        data = export.to_docx(content) if fmt == "docx" else export.to_pdf(content)
        stored = f"{secrets.token_hex(16)}.{fmt}"
        path = base / stored
        path.write_bytes(data)
        path.chmod(0o600)
        document.files = {**document.files, fmt: stored}
        db.session.commit()
    stem = export.file_stem(
        doc_type=str(document.doc_type), company=document.job.company_name, version=document.version
    )
    return path, f"{stem}.{fmt}", MIME[fmt]
