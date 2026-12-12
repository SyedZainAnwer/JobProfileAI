from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import AnalysisMethod, DocumentSource, DocumentType


class GenerateBody(BaseModel):
    job_id: int = Field(ge=1)
    type: DocumentType
    language: Literal["en", "de"] = "en"
    template: str | None = Field(default=None, max_length=40, description="CV only; suggested from the job title")
    use_ai: bool = Field(default=False, description="Refine the prose with the local LLM (fact-checked)")


class DocumentListQuery(BaseModel):
    job_id: int | None = Field(default=None, ge=1)
    type: DocumentType | None = None


class DocumentPath(BaseModel):
    document_id: int = Field(ge=1)


class ExportQuery(BaseModel):
    format: Literal["docx", "pdf"] = "pdf"


class EditBody(BaseModel):
    content: dict[str, Any]


class ApprovalBody(BaseModel):
    approved: bool = True


class DocumentJobRef(BaseModel):
    id: int
    title: str
    company_name: str


class DocumentSummaryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    job_id: int
    doc_type: DocumentType
    version: int
    language: str
    template: str | None
    source: DocumentSource
    method: AnalysisMethod
    model: str | None
    parent_id: int | None
    created_at: datetime
    approved_at: datetime | None
    job: DocumentJobRef


class DocumentOut(DocumentSummaryOut):
    content: dict[str, Any]
    warnings: list[str]
    placeholders: list[str]
    exported: list[str]  # formats already rendered for this version
    profile_changed: bool  # the profile changed since this version was generated


class TemplateOut(BaseModel):
    key: str
    label: str
    description: str
