import pymupdf
import pytest

from app.services import cv_service, profile_service

CV_TEXT = "Alex Example\nSkills: React, TypeScript, Kubernetes, GraphQL\nLanguages: English, German, French"


def make_pdf(text: str | None = CV_TEXT, *, password: str | None = None) -> bytes:
    doc = pymupdf.open()
    page = doc.new_page()
    if text:
        page.insert_text((72, 72), text, fontsize=11)
    if password:
        return doc.tobytes(encryption=pymupdf.PDF_ENCRYPT_AES_256, user_pw=password, owner_pw=password)
    return doc.tobytes()


def test_store_cv_extracts_text_and_suggests_new_skills(with_profile, tmp_path):
    profile = profile_service.get_profile()
    document, suggestions = cv_service.store_cv(
        profile, filename="../../My CV.pdf", content=make_pdf(), data_dir=tmp_path, max_bytes=1_000_000
    )
    assert document.original_filename == "My CV.pdf"  # path parts removed
    assert document.stored_name.endswith(".pdf") and "/" not in document.stored_name
    assert "Kubernetes" in document.extracted_text
    assert suggestions.skills == ["Kubernetes", "GraphQL"]  # React/TypeScript are already in the profile
    assert suggestions.languages == ["French"]
    stored = cv_service.file_path(document, tmp_path)
    assert stored.read_bytes().startswith(b"%PDF-")
    assert document.is_master


def test_new_upload_becomes_master_and_delete_promotes_previous(with_profile, tmp_path):
    profile = profile_service.get_profile()
    first, _ = cv_service.store_cv(profile, filename="a.pdf", content=make_pdf(), data_dir=tmp_path, max_bytes=10**6)
    second, _ = cv_service.store_cv(profile, filename="b.pdf", content=make_pdf(), data_dir=tmp_path, max_bytes=10**6)
    assert not first.is_master and second.is_master
    path = cv_service.file_path(second, tmp_path)
    cv_service.delete_document(second, tmp_path)
    assert not path.exists()
    assert first.is_master


@pytest.mark.parametrize(
    ("content", "code"),
    [
        (b"", "empty_file"),
        (b"PK\x03\x04 not a pdf", "unsupported_type"),
        (b"%PDF-1.7 garbage", "invalid_pdf"),
        (None, "no_text"),
        ("encrypted", "encrypted_pdf"),
    ],
)
def test_rejected_files(with_profile, tmp_path, content, code):
    if content is None:
        content = make_pdf(text=None)
    elif content == "encrypted":
        content = make_pdf(password="secret")
    with pytest.raises(cv_service.CvError) as exc:
        cv_service.store_cv(
            profile_service.get_profile(), filename="x.pdf", content=content, data_dir=tmp_path, max_bytes=10**6
        )
    assert exc.value.code == code
    assert not list((tmp_path / "uploads" / "cv").glob("*")) if (tmp_path / "uploads").exists() else True


def test_size_limit(with_profile, tmp_path):
    with pytest.raises(cv_service.CvError) as exc:
        cv_service.store_cv(
            profile_service.get_profile(), filename="x.pdf", content=make_pdf(), data_dir=tmp_path, max_bytes=100
        )
    assert exc.value.code == "file_too_large"
