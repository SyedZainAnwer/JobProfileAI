"""Interview preparation per application (Phase 6)."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.extensions import db
from app.models.application import Application
from app.models.base import JSONType, TimestampMixin, UTCDateTime, str_enum
from app.models.enums import AnalysisMethod


class InterviewPrep(TimestampMixin, db.Model):
    __tablename__ = "interview_preps"

    id: Mapped[int] = mapped_column(primary_key=True)
    application_id: Mapped[int] = mapped_column(
        ForeignKey("applications.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    content: Mapped[dict[str, Any]] = mapped_column(JSONType, nullable=False)  # app/interview/content.PrepContent
    notes: Mapped[dict[str, str]] = mapped_column(JSONType, nullable=False, default=dict)  # question key -> your notes
    warnings: Mapped[list[str]] = mapped_column(JSONType, nullable=False, default=list)
    method: Mapped[AnalysisMethod] = mapped_column(str_enum(AnalysisMethod, "interview_prep_method"), nullable=False)
    model: Mapped[str | None] = mapped_column(String(100))
    profile_signature: Mapped[str] = mapped_column(String(64), nullable=False)
    generated_at: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False)

    application: Mapped[Application] = relationship()
