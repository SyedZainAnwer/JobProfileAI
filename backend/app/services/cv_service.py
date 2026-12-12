"""CV upload: validation, storage under DATA_DIR and text extraction (PyMuPDF).

Security: only PDFs (checked by magic bytes, not by the name or the browser's content type), a size limit, a page
limit, a random stored file name (no user input in paths) and no logging of the CV's content.
"""

from __future__ import annotations

import hashlib
import logging
import re
import secrets
import unicodedata
from dataclasses import dataclass
from pathlib import Path

from app.extensions import db
from app.matching.skills import canonical_skill, find_skills
from app.models import CandidateProfile, CvDocument
from app.utils.time import utcnow

logger = logging.getLogger(__name__)

MAX_PAGES = 15
MAX_TEXT_CHARS = 60_000
PDF_MAGIC = b"%PDF-"
_LANGUAGE_WORDS = {
    "German": re.compile(r"\b(?:german|deutsch)\b", re.I),
    "English": re.compile(r"\b(?:english|englisch)\b", re.I),
    "French": re.compile(r"\b(?:french|französisch)\b", re.I),
    "Spanish": re.compile(r"\b(?:spanish|spanisch)\b", re.I),
    "Urdu": re.compile(r"\burdu\b", re.I),
    "Hindi": re.compile(r"\bhindi\b", re.I),
    "Arabic": re.compile(r"\b(?:arabic|arabisch)\b", re.I),
}


class CvError(Exception):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


@dataclass
class Suggestions:
    skills: list[str]
    languages: list[str]


def cv_dir(data_dir: Path) -> Path:
    path = data_dir / "uploads" / "cv"
    path.mkdir(parents=True, exist_ok=True)
    return path


def safe_display_name(filename: str | None) -> str:
    """Original name for display only: basename, no control characters, limited length."""
    name = (filename or "cv.pdf").replace("\\", "/").rsplit("/", 1)[-1]
    name = "".join(ch for ch in unicodedata.normalize("NFC", name) if unicodedata.category(ch)[0] != "C")
    return (name.strip() or "cv.pdf")[:200]


def extract_pdf_text(content: bytes) -> tuple[str, int]:
    import pymupdf

    try:
        doc = pymupdf.open(stream=content, filetype="pdf")
    except Exception as exc:  # PyMuPDF raises several types for corrupt files
        raise CvError("invalid_pdf", "The file could not be read as a PDF.") from exc
    with doc:
        if doc.needs_pass:
            raise CvError("encrypted_pdf", "The PDF is password-protected. Upload an unprotected copy.")
        if doc.page_count > MAX_PAGES:
            raise CvError("too_many_pages", f"The PDF has more than {MAX_PAGES} pages.")
        text = "\n".join(page.get_text("text") for page in doc)
        pages = doc.page_count
    # PDFs often contain zero-width / layout characters; keep normal whitespace.
    text = text.replace("​", "").replace(" ", " ")
    text = re.sub(r"[ \t]+\n", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    if len(text) < 50:
        raise CvError("no_text", "No text could be extracted. Scanned CVs (images) are not supported.")
    return text[:MAX_TEXT_CHARS], pages


def suggestions(text: str, profile: CandidateProfile) -> Suggestions:
    have = {canonical_skill(s.name) or s.name for s in profile.skills}
    for item in [*profile.experiences, *profile.projects]:
        have |= {canonical_skill(t) or t for t in item.technologies}
    skills = [s for s in find_skills(text) if s not in have]
    known_languages = {lang.language for lang in profile.languages}
    languages = [name for name, rx in _LANGUAGE_WORDS.items() if rx.search(text) and name not in known_languages]
    return Suggestions(skills=skills, languages=languages)


def store_cv(profile: CandidateProfile, *, filename: str | None, content: bytes, data_dir: Path, max_bytes: int):
    if not content:
        raise CvError("empty_file", "The file is empty.")
    if len(content) > max_bytes:
        raise CvError("file_too_large", f"The file is larger than {max_bytes // (1024 * 1024)} MB.")
    if not content.startswith(PDF_MAGIC):
        raise CvError("unsupported_type", "Only PDF files are supported.")

    text, pages = extract_pdf_text(content)
    stored_name = f"{secrets.token_hex(16)}.pdf"
    target = cv_dir(data_dir) / stored_name
    target.write_bytes(content)
    target.chmod(0o600)

    for existing in profile_documents(profile):
        existing.is_master = False
    document = CvDocument(
        profile_id=profile.id,
        original_filename=safe_display_name(filename),
        stored_name=stored_name,
        content_type="application/pdf",
        size_bytes=len(content),
        sha256=hashlib.sha256(content).hexdigest(),
        page_count=pages,
        extracted_text=text,
        is_master=True,
        uploaded_at=utcnow(),
    )
    db.session.add(document)
    db.session.commit()
    logger.info("Stored CV document %s (%d pages)", document.id, pages)
    return document, suggestions(text, profile)


def profile_documents(profile: CandidateProfile) -> list[CvDocument]:
    return list(
        db.session.execute(
            db.select(CvDocument).filter_by(profile_id=profile.id).order_by(CvDocument.uploaded_at.desc())
        ).scalars()
    )


def file_path(document: CvDocument, data_dir: Path) -> Path:
    base = cv_dir(data_dir).resolve()
    path = (base / document.stored_name).resolve()
    if path.parent != base:  # defence in depth: stored_name is generated, never user input
        raise CvError("invalid_path", "Invalid document path.")
    return path


def delete_document(document: CvDocument, data_dir: Path) -> None:
    path = file_path(document, data_dir)
    was_master = document.is_master
    profile_id = document.profile_id
    db.session.delete(document)
    db.session.flush()
    if was_master:
        latest = db.session.execute(
            db.select(CvDocument).filter_by(profile_id=profile_id).order_by(CvDocument.uploaded_at.desc()).limit(1)
        ).scalar_one_or_none()
        if latest:
            latest.is_master = True
    db.session.commit()
    path.unlink(missing_ok=True)
