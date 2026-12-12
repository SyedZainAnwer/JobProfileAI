import io
import stat
from datetime import date

import pytest

from app.extensions import db
from app.models import AnalysisMethod, ApplicationDocument, DocumentSource, DocumentType
from app.services import cv_service, document_service, profile_service
from tests.conftest import make_job

TODAY = date(2026, 12, 12)


@pytest.fixture
def job(with_profile):
    return make_job()


def generate(job, doc_type=DocumentType.COVER_LETTER, **kwargs):
    return document_service.generate(job_id=job.id, doc_type=doc_type, language="en", today=TODAY, **kwargs)


def test_regenerate_keeps_previous_versions(job):
    first = generate(job)
    first_content = dict(first.content)
    second = generate(job)
    cv = generate(job, DocumentType.CV)

    assert (first.version, second.version, cv.version) == (1, 2, 1)
    db.session.expire_all()
    rows = document_service.list_documents(job.id, DocumentType.COVER_LETTER)
    assert [d.version for d in rows] == [2, 1]
    assert db.session.get(ApplicationDocument, first.id).content == first_content
    assert first.source == DocumentSource.GENERATED and first.method == AnalysisMethod.RULES
    assert cv.template == "frontend"  # suggested from "Frontend Developer (React)"
    assert any("placeholder" in w for w in first.warnings)


def test_edit_creates_new_version_and_leaves_original(job):
    original = generate(job, DocumentType.ANSWERS)
    before = dict(original.content)
    content = dict(original.content)
    content["answers"] = [dict(a) for a in content["answers"]]
    content["answers"][1]["answer"] = "I use your booking product myself."

    edited = document_service.save_edit(original, content)
    assert edited.version == 2 and edited.parent_id == original.id
    assert edited.source == DocumentSource.EDITED
    db.session.expire_all()
    assert db.session.get(ApplicationDocument, original.id).content == before

    with pytest.raises(document_service.DocumentError) as exc:
        document_service.save_edit(edited, edited.content)
    assert exc.value.code == "no_changes"
    with pytest.raises(document_service.DocumentError) as exc:
        document_service.save_edit(edited, {"kind": "cover_letter"})
    assert exc.value.code == "invalid_content"
    letter_shape = generate(job).content
    with pytest.raises(document_service.DocumentError) as exc:
        document_service.save_edit(edited, letter_shape)
    assert exc.value.message == "The content does not match the document type."


def test_approval_requires_filled_placeholders_and_keeps_content(job):
    document = generate(job, DocumentType.ANSWERS)
    with pytest.raises(document_service.DocumentError) as exc:
        document_service.set_approval(document, True)
    assert exc.value.code == "placeholders_left"

    content = {
        "kind": "answers",
        "answers": [
            {"key": a["key"], "question": a["question"], "answer": "Filled in."} for a in document.content["answers"]
        ],
    }
    final = document_service.save_edit(document, content)
    approved = document_service.set_approval(final, True)
    assert approved.approved_at is not None and approved.content == final.content
    assert document_service.set_approval(final, False).approved_at is None


def test_export_is_rendered_once_and_private(job, settings):
    document = generate(job, DocumentType.CV)
    path, name, mime = document_service.export_file(document, "pdf", settings.data_dir)
    assert name == "cv_Acme-Example-GmbH_v1.pdf" and mime == "application/pdf"
    assert path.read_bytes().startswith(b"%PDF-")
    assert stat.S_IMODE(path.stat().st_mode) == 0o600
    again, _, _ = document_service.export_file(document, "pdf", settings.data_dir)
    assert again == path
    docx, name, _ = document_service.export_file(document, "docx", settings.data_dir)
    assert name.endswith(".docx") and docx.read_bytes().startswith(b"PK")
    assert set(document.files) == {"pdf", "docx"}


def test_generate_errors(seeded, job):
    with pytest.raises(document_service.DocumentError) as exc:
        document_service.generate(job_id=999, doc_type=DocumentType.CV, language="en")
    assert exc.value.status == 404
    with pytest.raises(document_service.DocumentError) as exc:
        generate(job, DocumentType.CV, template="nope")
    assert exc.value.code == "unknown_template"


def test_generate_without_profile(seeded):
    job = make_job()
    with pytest.raises(document_service.DocumentError) as exc:
        generate(job)
    assert exc.value.code == "no_profile"


def docx_bytes(text: str) -> bytes:
    from docx import Document

    doc = Document()
    for line in text.split("\n"):
        doc.add_paragraph(line)
    table = doc.add_table(rows=1, cols=2)
    table.rows[0].cells[0].text = "Languages"
    table.rows[0].cells[1].text = "German, French"
    out = io.BytesIO()
    doc.save(out)
    return out.getvalue()


def test_docx_cv_upload(with_profile, settings):
    profile = profile_service.get_profile()
    content = docx_bytes("Alex Example\nSoftware developer with Kubernetes and React experience.\nProjects and more.")
    document, suggestions = cv_service.store_cv(
        profile, filename="cv.docx", content=content, data_dir=settings.data_dir, max_bytes=settings.cv_max_bytes
    )
    assert document.content_type == cv_service.DOCX_TYPE and document.page_count is None
    assert document.stored_name.endswith(".docx")
    assert "Languages | German, French" in document.extracted_text
    assert "Kubernetes" in suggestions.skills and "French" in suggestions.languages
    assert cv_service.file_path(document, settings.data_dir).read_bytes() == content  # original unchanged


def test_zip_without_word_document_is_rejected(with_profile, settings):
    import zipfile

    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as archive:
        archive.writestr("hello.txt", "x" * 100)
    with pytest.raises(cv_service.CvError) as exc:
        cv_service.store_cv(
            profile_service.get_profile(),
            filename="x.docx",
            content=out.getvalue(),
            data_dir=settings.data_dir,
            max_bytes=settings.cv_max_bytes,
        )
    assert exc.value.code == "unsupported_type"
