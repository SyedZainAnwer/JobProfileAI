"""Interview preparation: build (rules, optionally AI practice answers), keep your notes across rebuilds."""

from __future__ import annotations

import logging
from datetime import date

from app.ai.ollama import OllamaClient
from app.extensions import db
from app.interview import ai
from app.interview.builder import build_prep
from app.interview.content import PrepContent
from app.matching.requirements import JobRequirements, extract_requirements
from app.models import AnalysisMethod, Application, EmploymentType, InterviewPrep, Seniority
from app.services import matching_service, profile_service
from app.services.application_service import ApplicationError
from app.studio.builder import JobContext
from app.utils.time import utcnow

logger = logging.getLogger(__name__)

GENERAL_NOTES = "general"
MAX_NOTE_CHARS = 5000


def get(application: Application) -> InterviewPrep | None:
    return db.session.execute(
        db.select(InterviewPrep).where(InterviewPrep.application_id == application.id)
    ).scalar_one_or_none()


def job_context(application: Application) -> JobContext:
    """Requirements of the linked job; for manual applications (or deleted jobs) from the stored description."""
    if application.job is not None:
        requirements = JobRequirements.model_validate(matching_service.ensure_analysis(application.job).requirements)
        city = application.job.city
    else:
        requirements = extract_requirements(
            title=application.job_title,
            description=application.description_snapshot,
            description_language=None,
            seniority=Seniority.UNKNOWN,
            employment_type=EmploymentType.UNKNOWN,
        )
        city = None
    return JobContext(
        title=application.job_title.strip(),
        company=application.company.strip(),
        city=city,
        required=list(requirements.required_skills),
        optional=list(requirements.optional_skills),
        responsibilities=list(requirements.responsibilities),
    )


def generate(
    application: Application, *, client: OllamaClient | None = None, today: date | None = None
) -> InterviewPrep:
    profile = profile_service.get_profile()
    if profile is None:
        raise ApplicationError(409, "no_profile", "Create your profile first.")
    ctx = job_context(application)
    content = build_prep(profile, ctx)
    warnings: list[str] = []
    method, model = AnalysisMethod.RULES, None
    if client is not None:
        content, warnings = ai.add_practice_answers(client, content, profile, ctx, today or date.today())
        method, model = AnalysisMethod.LLM, client.model

    signature = profile_service.signature(profile)
    keys = {q.key for q in content.questions} | {GENERAL_NOTES}
    prep = get(application)
    if prep is None:
        prep = InterviewPrep(application_id=application.id, notes={})
    prep.notes = {k: v for k, v in (prep.notes or {}).items() if k in keys}
    prep.content = content.model_dump(mode="json")
    prep.warnings = warnings
    prep.method = method
    prep.model = model
    prep.profile_signature = signature
    prep.generated_at = utcnow()
    db.session.add(prep)
    db.session.commit()
    logger.info("Built interview preparation for application %s (%s)", application.id, method)
    return prep


def save_notes(prep: InterviewPrep, notes: dict[str, str]) -> InterviewPrep:
    """Merge notes by question key; an empty text removes the note."""
    keys = {q["key"] for q in prep.content["questions"]} | {GENERAL_NOTES}
    unknown = sorted(set(notes) - keys)
    if unknown:
        raise ApplicationError(422, "unknown_question", "Unknown question key.", {"keys": unknown})
    merged = dict(prep.notes or {})
    for key, text in notes.items():
        text = text.strip()[:MAX_NOTE_CHARS]
        if text:
            merged[key] = text
        else:
            merged.pop(key, None)
    prep.notes = merged
    db.session.commit()
    return prep


def content_of(prep: InterviewPrep) -> PrepContent:
    return PrepContent.model_validate(prep.content)
