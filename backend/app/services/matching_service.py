"""Job analysis + matching orchestration.

- `refresh_stale()` runs in the worker: it (re)analyses and scores active jobs whose match is missing or outdated.
  A match is outdated when the job content or the "context signature" (profile, weights, scoring/rules version,
  embedding model, current month) changed. Only the worker loads the embedding model.
- `analyze_with_ai()` / `explain_with_ai()` run on demand (one job) and need Ollama.
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from datetime import date

from flask import current_app
from sqlalchemy import and_, func, or_

from app.ai.analysis import llm_explanation, llm_requirements
from app.ai.embeddings import Embedder, embeddings_installed, get_embedder
from app.ai.ollama import OllamaClient
from app.extensions import db
from app.matching.requirements import RULES_VERSION, JobRequirements, extract_requirements
from app.matching.scoring import (
    CATEGORY_LABELS,
    SCORING_VERSION,
    JobFacts,
    MatchResult,
    ProfileSnapshot,
    SemanticResult,
    score_match,
)
from app.matching.semantic import ProfileChunk, compute_semantic
from app.models import AnalysisMethod, CandidateProfile, Job, JobAnalysis, JobMatch, JobSkill, Recommendation
from app.normalization.text import sha256_hex
from app.services import profile_service, settings_service
from app.utils.time import utcnow

logger = logging.getLogger(__name__)

PENDING_SIGNATURE = "pending"  # stored when a match was computed without the semantic part it should have
RECOMMENDATION_LABELS = {
    Recommendation.STRONG: "Strong match",
    Recommendation.GOOD: "Good match",
    Recommendation.POSSIBLE: "Possible match",
    Recommendation.LOW: "Low priority",
}


class NoProfileError(Exception):
    pass


class NotFoundError(Exception):
    pass


@dataclass
class MatchContext:
    profile: CandidateProfile
    snapshot: ProfileSnapshot
    weights: dict[str, float]
    signature: str
    embedding_id: str
    embedder: Embedder | None = None
    profile_chunks: list[ProfileChunk] | None = None
    profile_vectors: list[list[float]] | None = None


def _settings():
    return current_app.extensions["jobpilot_settings"]


def embedding_id() -> str:
    """Model the semantic component is (supposed to be) computed with, or 'none'."""
    settings = _settings()
    if settings.embeddings_enabled and embeddings_installed():
        return settings.embedding_model
    return "none"


def build_context(*, load_embedder: bool, today: date | None = None) -> MatchContext | None:
    profile = profile_service.get_profile()
    if profile is None:
        return None
    today = today or date.today()
    weights = settings_service.get_matching_settings().weights.model_dump()
    emb_id = embedding_id()
    signature = sha256_hex(
        profile_service.signature(profile),
        json.dumps(weights, sort_keys=True),
        SCORING_VERSION,
        RULES_VERSION,
        emb_id,
        today.strftime("%Y-%m"),  # experience years and graduation status move with time
    )
    ctx = MatchContext(
        profile=profile,
        snapshot=profile_service.snapshot(profile, today),
        weights=weights,
        signature=signature,
        embedding_id=emb_id,
    )
    if load_embedder and emb_id != "none":
        ctx.embedder = get_embedder(emb_id, enabled=True)
        if ctx.embedder is not None:
            ctx.profile_chunks = profile_service.chunks(profile)
            ctx.profile_vectors = (
                ctx.embedder.encode([c.text for c in ctx.profile_chunks]) if ctx.profile_chunks else []
            )
    return ctx


def job_facts(job: Job) -> JobFacts:
    return JobFacts(
        title=job.title,
        company_normalized=job.company_normalized,
        description=job.description_text or "",
        city=job.city,
        country=job.country,
        work_mode=job.work_mode,
        employment_type=job.employment_type,
        seniority=job.seniority,
        salary_min=job.salary_min,
        salary_max=job.salary_max,
        salary_currency=job.salary_currency,
        salary_period=job.salary_period,
    )


# --- Analysis ----------------------------------------------------------------------------------------------------


def get_analysis(job_id: int) -> JobAnalysis | None:
    return db.session.execute(db.select(JobAnalysis).filter_by(job_id=job_id)).scalar_one_or_none()


def _save_analysis(job: Job, req: JobRequirements, method: AnalysisMethod, model: str | None) -> JobAnalysis:
    analysis = get_analysis(job.id)
    if analysis is None:
        analysis = JobAnalysis(job_id=job.id)
        db.session.add(analysis)
    analysis.job_content_hash = job.content_hash
    analysis.method = method
    analysis.version = RULES_VERSION if method == AnalysisMethod.RULES else f"llm-1:{model}"[:20]
    analysis.model = model
    analysis.requirements = req.model_dump(mode="json")
    analysis.graduate_friendly = req.graduate_friendly
    analysis.analyzed_at = utcnow()
    if analysis.skills:
        analysis.skills = []  # delete old rows before inserting new ones (unique per analysis + skill)
        db.session.flush()
    skills = [(s, True) for s in req.required_skills] + [(s, False) for s in req.optional_skills]
    analysis.skills = [JobSkill(job_id=job.id, skill=name[:100], required=required) for name, required in skills]
    return analysis


def rules_requirements(job: Job) -> JobRequirements:
    return extract_requirements(
        title=job.title,
        description=job.description_text,
        description_language=job.description_language,
        seniority=job.seniority,
        employment_type=job.employment_type,
    )


def ensure_analysis(job: Job) -> JobAnalysis:
    """Rule-based analysis, redone when the job text or the rules changed. LLM analyses are kept while valid."""
    analysis = get_analysis(job.id)
    outdated = (
        analysis is None
        or analysis.job_content_hash != job.content_hash
        or (analysis.method == AnalysisMethod.RULES and analysis.version != RULES_VERSION)
    )
    if outdated:
        analysis = _save_analysis(job, rules_requirements(job), AnalysisMethod.RULES, None)
        db.session.flush()
    return analysis  # type: ignore[return-value]


# --- Scoring -----------------------------------------------------------------------------------------------------


def summarize(result: MatchResult) -> str:
    """Deterministic one-paragraph explanation built from the breakdown."""
    parts = [f"{RECOMMENDATION_LABELS[result.recommendation]}."]
    strengths = [CATEGORY_LABELS[c.key].lower() for c in result.categories if c.status == "confirmed"]
    if strengths:
        parts.append("Fits on " + ", ".join(strengths) + ".")
    if result.matching_skills:
        names = [m["skill"] for m in result.matching_skills if m["required"]][:6]
        if names:
            parts.append("Matching required skills: " + ", ".join(names) + ".")
    if result.missing_skills:
        parts.append("Missing: " + ", ".join(result.missing_skills[:6]) + ".")
    parts += result.concerns[:2]
    if result.coverage < 0.6:
        parts.append("The posting leaves out a lot of information, so this score is less certain.")
    return " ".join(parts)


def _stored_semantic(match: JobMatch | None) -> SemanticResult | None:
    if match is None or match.semantic_similarity is None:
        return None
    return SemanticResult(
        similarity=match.semantic_similarity,
        raw=match.breakdown.get("semantic_raw", 0.0),
        relevant_experience=match.breakdown.get("relevant_experience", []),
    )


def compute_match(job: Job, ctx: MatchContext) -> JobMatch:
    analysis = ensure_analysis(job)
    req = JobRequirements.model_validate(analysis.requirements)
    match = db.session.execute(db.select(JobMatch).filter_by(job_id=job.id)).scalar_one_or_none()

    signature = ctx.signature
    semantic: SemanticResult | None = None
    if ctx.embedder is not None and ctx.profile_chunks is not None and ctx.profile_vectors is not None:
        semantic = compute_semantic(
            ctx.embedder, ctx.profile_chunks, ctx.profile_vectors, job.title, job.description_text
        )
    elif ctx.embedding_id != "none":
        # Web process (no model loaded): reuse the stored semantic part if it is still valid, else let the worker
        # recompute this match later.
        reusable = (
            match is not None
            and match.profile_signature == ctx.signature
            and match.job_content_hash == job.content_hash
        )
        semantic = _stored_semantic(match) if reusable else None
        if semantic is None:
            signature = PENDING_SIGNATURE

    result = score_match(job_facts(job), req, ctx.snapshot, weights=ctx.weights, semantic=semantic)
    breakdown = result.breakdown()
    breakdown["summary"] = summarize(result)
    breakdown["semantic_raw"] = semantic.raw if semantic else None
    breakdown["analysis_method"] = analysis.method.value

    if match is None:
        match = JobMatch(job_id=job.id)
        db.session.add(match)
    match.inputs_hash = sha256_hex(signature, job.content_hash, json.dumps(analysis.requirements, sort_keys=True))
    match.job_content_hash = job.content_hash
    match.profile_signature = signature
    match.overall_score = result.overall_score
    match.coverage = result.coverage
    match.recommendation = result.recommendation
    match.breakdown = breakdown
    match.semantic_similarity = result.semantic_similarity
    match.computed_at = utcnow()
    return match


def _stale_filter(signature: str):
    return or_(
        JobMatch.id.is_(None),
        JobMatch.profile_signature != signature,
        JobMatch.job_content_hash != Job.content_hash,
    )


def _visible():
    return and_(Job.is_active.is_(True), Job.duplicate_of_id.is_(None))


def refresh_stale(limit: int | None = None, ctx: MatchContext | None = None) -> int:
    """Score up to `limit` jobs whose match is missing or outdated. Returns the number of jobs scored."""
    ctx = ctx or build_context(load_embedder=True)
    if ctx is None:
        return 0
    limit = limit or _settings().matching_batch_size
    jobs = list(
        db.session.execute(
            db.select(Job)
            .outerjoin(JobMatch, JobMatch.job_id == Job.id)
            .where(_visible(), _stale_filter(ctx.signature))
            .order_by(Job.first_seen_at.desc(), Job.id.desc())
            .limit(limit)
        )
        .unique()
        .scalars()
    )
    for index, job in enumerate(jobs, start=1):
        compute_match(job, ctx)
        if index % 25 == 0:
            db.session.commit()
    db.session.commit()
    return len(jobs)


def refresh_job(job: Job) -> JobMatch | None:
    ctx = build_context(load_embedder=False)
    if ctx is None:
        return None
    match = compute_match(job, ctx)
    db.session.commit()
    return match


def status() -> dict:
    ctx = build_context(load_embedder=False)
    total = db.session.execute(db.select(func.count(Job.id)).where(_visible())).scalar_one()
    if ctx is None:
        return {"profile_exists": False, "total_jobs": total, "scored_jobs": 0, "pending_jobs": total}
    pending = db.session.execute(
        db.select(func.count(Job.id))
        .outerjoin(JobMatch, JobMatch.job_id == Job.id)
        .where(_visible(), _stale_filter(ctx.signature))
    ).scalar_one()
    return {"profile_exists": True, "total_jobs": total, "scored_jobs": total - pending, "pending_jobs": pending}


def get_match(job_id: int) -> JobMatch | None:
    return db.session.execute(db.select(JobMatch).filter_by(job_id=job_id)).scalar_one_or_none()


def matches_for(job_ids: list[int]) -> dict[int, JobMatch]:
    if not job_ids:
        return {}
    rows = db.session.execute(db.select(JobMatch).where(JobMatch.job_id.in_(job_ids))).scalars()
    return {m.job_id: m for m in rows}


# --- On-demand AI ------------------------------------------------------------------------------------------------


def ollama_client() -> OllamaClient:
    settings = _settings()
    return OllamaClient(
        settings.ollama_url,
        settings.ollama_model,
        timeout=settings.ollama_timeout_seconds,
        allow_remote=settings.ollama_allow_remote,
    )


def _job_or_raise(job_id: int) -> Job:
    job = db.session.get(Job, job_id)
    if job is None:
        raise NotFoundError("Job not found.")
    return job


def analyze_with_ai(job_id: int, client: OllamaClient) -> JobMatch:
    """LLM requirement extraction (validated against the job text), then rescoring."""
    job = _job_or_raise(job_id)
    if profile_service.get_profile() is None:
        raise NoProfileError("Create your profile first.")
    fallback = rules_requirements(job)
    req = llm_requirements(
        client, title=job.title, company=job.company_name, description=job.description_text or "", fallback=fallback
    )
    _save_analysis(job, req, AnalysisMethod.LLM, client.model)
    db.session.flush()
    match = refresh_job(job)
    assert match is not None
    return match


def explanation_facts(match: JobMatch, profile: CandidateProfile) -> dict:
    job = match.job
    b = match.breakdown
    return {
        "job": {"title": job.title, "company": job.company_name, "location": job.location_raw},
        "recommendation": RECOMMENDATION_LABELS[match.recommendation],
        "categories": [
            {
                "category": c["label"],
                "status": c["status"],
                "findings": [comp["detail"] for comp in c["components"]],
            }
            for c in b.get("categories", [])
        ],
        "matching_skills": [m["skill"] for m in b.get("matching_skills", [])],
        "missing_required_skills": b.get("missing_skills", []),
        "missing_nice_to_have_skills": b.get("missing_optional_skills", []),
        "concerns": b.get("concerns", []),
        "not_stated_in_posting": b.get("missing_information", []),
        "candidate": {
            "headline": profile.headline,
            "most_relevant_experience": b.get("relevant_experience", []),
        },
        "note": "Information that is not stated in the posting is unknown, not a negative.",
    }


def explain_with_ai(job_id: int, client: OllamaClient) -> JobMatch:
    job = _job_or_raise(job_id)
    profile = profile_service.get_profile()
    if profile is None:
        raise NoProfileError("Create your profile first.")
    match = get_match(job.id) or refresh_job(job)
    assert match is not None
    match.ai_explanation = {**llm_explanation(client, explanation_facts(match, profile)), "model": client.model}
    match.ai_explanation_inputs_hash = match.inputs_hash
    match.ai_explained_at = utcnow()
    db.session.commit()
    return match


def set_override(job_id: int, recommendation: Recommendation | None, note: str | None) -> JobMatch:
    job = _job_or_raise(job_id)
    match = get_match(job.id) or refresh_job(job)
    if match is None:
        raise NoProfileError("Create your profile first.")
    match.recommendation_override = recommendation
    match.override_note = note.strip() if note and note.strip() else None
    match.overridden_at = utcnow() if recommendation or match.override_note else None
    db.session.commit()
    return match
