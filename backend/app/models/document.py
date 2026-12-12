"""Application documents (tailored CV, cover letter, application answers).

Versions are immutable: generating again or saving an edit always inserts a new row with the next version number
for the same job and document type. Content is never updated in place, so every version can be reproduced.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.extensions import db
from app.models.base import JSONType, UTCDateTime, str_enum
from app.models.enums import AnalysisMethod, DocumentSource, DocumentType
from app.models.job import Job


class ApplicationDocument(db.Model):
    __tablename__ = "application_documents"
    __table_args__ = (UniqueConstraint("job_id", "doc_type", "version"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    job_id: Mapped[int] = mapped_column(ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False, index=True)
    doc_type: Mapped[DocumentType] = mapped_column(str_enum(DocumentType, "document_type"), nullable=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    language: Mapped[str] = mapped_column(String(2), nullable=False)  # 'en' or 'de'
    template: Mapped[str | None] = mapped_column(String(40))  # CV template key
    source: Mapped[DocumentSource] = mapped_column(str_enum(DocumentSource, "document_source"), nullable=False)
    method: Mapped[AnalysisMethod] = mapped_column(str_enum(AnalysisMethod, "document_method"), nullable=False)
    model: Mapped[str | None] = mapped_column(String(100))
    parent_id: Mapped[int | None] = mapped_column(ForeignKey("application_documents.id", ondelete="SET NULL"))

    content: Mapped[dict[str, Any]] = mapped_column(JSONType, nullable=False)
    # Notes for the user: facts the generator could not find, AI sentences it removed, open placeholders.
    warnings: Mapped[list[str]] = mapped_column(JSONType, nullable=False, default=list)
    # Exported files under DATA_DIR/documents: {"docx": "<random>.docx", "pdf": "<random>.pdf"}.
    files: Mapped[dict[str, str]] = mapped_column(JSONType, nullable=False, default=dict)
    profile_signature: Mapped[str] = mapped_column(String(64), nullable=False)

    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False)
    approved_at: Mapped[datetime | None] = mapped_column(UTCDateTime())  # human approval, nothing is sent

    job: Mapped[Job] = relationship()
