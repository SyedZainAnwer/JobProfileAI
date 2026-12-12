"""Job analysis (extracted requirements), match results and saved jobs."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import Boolean, Float, ForeignKey, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.extensions import db
from app.models.base import JSONType, UTCDateTime, str_enum
from app.models.enums import AnalysisMethod, Recommendation
from app.models.job import Job


class JobAnalysis(db.Model):
    """Requirements extracted from a job description (rules, optionally refined by the local LLM)."""

    __tablename__ = "job_analyses"

    id: Mapped[int] = mapped_column(primary_key=True)
    job_id: Mapped[int] = mapped_column(ForeignKey("jobs.id", ondelete="CASCADE"), unique=True, nullable=False)
    job_content_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    method: Mapped[AnalysisMethod] = mapped_column(str_enum(AnalysisMethod, "analysis_method"), nullable=False)
    version: Mapped[str] = mapped_column(String(20), nullable=False)
    model: Mapped[str | None] = mapped_column(String(100))
    # Validated JobRequirements (see app/matching/requirements.py).
    requirements: Mapped[dict[str, Any]] = mapped_column(JSONType, nullable=False, default=dict)
    graduate_friendly: Mapped[bool | None] = mapped_column(Boolean)
    analyzed_at: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False)

    job: Mapped[Job] = relationship()
    skills: Mapped[list[JobSkill]] = relationship(cascade="all, delete-orphan", back_populates="analysis")


class JobSkill(db.Model):
    """Canonical skills per job, denormalised from JobAnalysis for filtering and facets."""

    __tablename__ = "job_skills"
    __table_args__ = (UniqueConstraint("analysis_id", "skill"), Index("ix_job_skills_skill", "skill"))

    id: Mapped[int] = mapped_column(primary_key=True)
    analysis_id: Mapped[int] = mapped_column(ForeignKey("job_analyses.id", ondelete="CASCADE"), nullable=False)
    job_id: Mapped[int] = mapped_column(ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False, index=True)
    skill: Mapped[str] = mapped_column(String(100), nullable=False)
    required: Mapped[bool] = mapped_column(Boolean, nullable=False)

    analysis: Mapped[JobAnalysis] = relationship(back_populates="skills")


class JobMatch(db.Model):
    """Deterministic match result for a job against the candidate profile.

    `inputs_hash` covers the profile, job content, analysis, weights, scoring version and embedding model, so a
    result is recomputed exactly when one of its inputs changes. The user's override survives recomputation.
    """

    __tablename__ = "job_matches"
    __table_args__ = (Index("ix_job_matches_score", "overall_score"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    job_id: Mapped[int] = mapped_column(ForeignKey("jobs.id", ondelete="CASCADE"), unique=True, nullable=False)
    inputs_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    job_content_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    profile_signature: Mapped[str] = mapped_column(String(64), nullable=False)

    overall_score: Mapped[int] = mapped_column(Integer, nullable=False)
    coverage: Mapped[float] = mapped_column(Float, nullable=False)  # share of the weights with information
    recommendation: Mapped[Recommendation] = mapped_column(str_enum(Recommendation, "recommendation"), nullable=False)
    breakdown: Mapped[dict[str, Any]] = mapped_column(JSONType, nullable=False, default=dict)
    semantic_similarity: Mapped[float | None] = mapped_column(Float)
    computed_at: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False)

    ai_explanation: Mapped[dict[str, Any] | None] = mapped_column(JSONType)
    ai_explanation_inputs_hash: Mapped[str | None] = mapped_column(String(64))
    ai_explained_at: Mapped[datetime | None] = mapped_column(UTCDateTime())

    recommendation_override: Mapped[Recommendation | None] = mapped_column(
        str_enum(Recommendation, "recommendation_override")
    )
    override_note: Mapped[str | None] = mapped_column(Text)
    overridden_at: Mapped[datetime | None] = mapped_column(UTCDateTime())

    job: Mapped[Job] = relationship()

    @property
    def effective_recommendation(self) -> Recommendation:
        return self.recommendation_override or self.recommendation


class SavedJob(db.Model):
    __tablename__ = "saved_jobs"

    id: Mapped[int] = mapped_column(primary_key=True)
    job_id: Mapped[int] = mapped_column(ForeignKey("jobs.id", ondelete="CASCADE"), unique=True, nullable=False)
    note: Mapped[str | None] = mapped_column(String(1000))
    saved_at: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False)
