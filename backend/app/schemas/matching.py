from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel

from app.models.enums import AnalysisMethod, Recommendation


class AnalysisOut(BaseModel):
    method: AnalysisMethod
    model: str | None
    analyzed_at: datetime
    requirements: dict[str, Any]


class OverrideOut(BaseModel):
    recommendation: Recommendation | None
    note: str | None
    at: datetime | None


class MatchOut(BaseModel):
    job_id: int
    score: int
    recommendation: Recommendation
    effective_recommendation: Recommendation
    coverage: float
    computed_at: datetime
    up_to_date: bool
    semantic_similarity: float | None
    breakdown: dict[str, Any]
    analysis: AnalysisOut | None
    ai_explanation: dict[str, Any] | None
    ai_explained_at: datetime | None
    ai_explanation_outdated: bool
    override: OverrideOut

    @classmethod
    def from_match(cls, match, analysis) -> MatchOut:
        return cls(
            job_id=match.job_id,
            score=match.overall_score,
            recommendation=match.recommendation,
            effective_recommendation=match.effective_recommendation,
            coverage=match.coverage,
            computed_at=match.computed_at,
            up_to_date=match.job_content_hash == match.job.content_hash and match.profile_signature != "pending",
            semantic_similarity=match.semantic_similarity,
            breakdown=match.breakdown,
            analysis=(
                AnalysisOut(
                    method=analysis.method,
                    model=analysis.model,
                    analyzed_at=analysis.analyzed_at,
                    requirements=analysis.requirements,
                )
                if analysis
                else None
            ),
            ai_explanation=match.ai_explanation,
            ai_explained_at=match.ai_explained_at,
            ai_explanation_outdated=bool(match.ai_explanation)
            and match.ai_explanation_inputs_hash != match.inputs_hash,
            override=OverrideOut(
                recommendation=match.recommendation_override, note=match.override_note, at=match.overridden_at
            ),
        )


class ProviderStatus(BaseModel):
    enabled: bool
    available: bool
    model: str
    detail: str | None = None


class MatchingStatusOut(BaseModel):
    profile_exists: bool
    total_jobs: int
    scored_jobs: int
    pending_jobs: int
    embeddings: ProviderStatus


class AiStatusOut(BaseModel):
    embeddings: ProviderStatus
    llm: ProviderStatus
