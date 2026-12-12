"""Read-side queries for jobs (listing, filtering, facets)."""

from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import Select, exists, func, or_

from app.extensions import db
from app.models import Job, JobAnalysis, JobMatch, JobSkill, JobSource, SavedJob, Seniority
from app.normalization.location import canonical_city, city_aliases
from app.normalization.text import normalize_company
from app.schemas.jobs import JobListQuery
from app.utils.time import utcnow

SORT_COLUMNS = {
    "score": JobMatch.overall_score,
    "salary": func.coalesce(Job.salary_max, Job.salary_min),
    "published_at": Job.published_at,
    "first_seen_at": Job.first_seen_at,
    "title": Job.title,
    "company": Job.company_name,
}


@dataclass
class Page:
    items: list[Job]
    total: int
    page: int
    page_size: int

    @property
    def total_pages(self) -> int:
        return max(1, -(-self.total // self.page_size))


def _like(value: str) -> str:
    escaped = value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


def _filtered(query: Select, params: JobListQuery) -> Select:
    if not params.include_inactive:
        query = query.where(Job.is_active.is_(True))
    if not params.include_duplicates:
        query = query.where(Job.duplicate_of_id.is_(None))
    if params.q:
        pattern = _like(params.q)
        query = query.where(
            or_(
                Job.title.ilike(pattern, escape="\\"),
                Job.company_name.ilike(pattern, escape="\\"),
                Job.description_text.ilike(pattern, escape="\\"),
            )
        )
    if params.city:
        conditions = [Job.city == canonical_city(params.city)]
        conditions += [Job.location_raw.ilike(_like(alias), escape="\\") for alias in city_aliases(params.city)]
        query = query.where(or_(*conditions))
    if params.company:
        query = query.where(Job.company_normalized == normalize_company(params.company))
    if params.source:
        query = query.join(JobSource, Job.source_id == JobSource.id).where(JobSource.key == params.source)
    if params.work_mode:
        query = query.where(Job.work_mode == params.work_mode)
    if params.employment_type:
        query = query.where(Job.employment_type == params.employment_type)
    if params.seniority:
        query = query.where(Job.seniority == params.seniority)
    if params.language:
        query = query.where(Job.description_language == params.language)
    if params.skill:
        query = query.where(
            exists().where(JobSkill.job_id == Job.id, func.lower(JobSkill.skill) == params.skill.strip().lower())
        )
    if params.min_score is not None:
        query = query.where(JobMatch.overall_score >= params.min_score)
    if params.recommendation:
        query = query.where(
            func.coalesce(JobMatch.recommendation_override, JobMatch.recommendation) == params.recommendation
        )
    if params.graduate_friendly is True:
        query = query.where(
            or_(
                exists().where(JobAnalysis.job_id == Job.id, JobAnalysis.graduate_friendly.is_(True)),
                Job.seniority.in_([Seniority.JUNIOR, Seniority.INTERN]),
            )
        )
    if params.saved is not None:
        is_saved = exists().where(SavedJob.job_id == Job.id)
        query = query.where(is_saved if params.saved else ~is_saved)
    return query


def _with_match(query: Select) -> Select:
    return query.outerjoin(JobMatch, JobMatch.job_id == Job.id)


def list_jobs(params: JobListQuery) -> Page:
    base = _filtered(_with_match(db.select(Job)), params)
    total = db.session.execute(_filtered(_with_match(db.select(func.count(Job.id))), params)).scalar_one()

    column = SORT_COLUMNS[params.sort]
    ordering = column.asc() if params.order == "asc" else column.desc()
    tiebreak = Job.published_at.desc().nulls_last() if params.sort in ("score", "salary") else Job.id.desc()
    query = (
        base.order_by(ordering.nulls_last(), tiebreak, Job.id.desc())
        .limit(params.page_size)
        .offset((params.page - 1) * params.page_size)
    )
    items = list(db.session.execute(query).unique().scalars())
    return Page(items=items, total=total, page=params.page, page_size=params.page_size)


def get_job(job_id: int) -> Job | None:
    return db.session.get(Job, job_id)


def saved_ids(job_ids: list[int]) -> set[int]:
    if not job_ids:
        return set()
    return set(db.session.execute(db.select(SavedJob.job_id).where(SavedJob.job_id.in_(job_ids))).scalars())


def skills_for(job_ids: list[int]) -> dict[int, list[str]]:
    """Required skills first, then optional, per job."""
    result: dict[int, list[str]] = {}
    if not job_ids:
        return result
    rows = db.session.execute(
        db.select(JobSkill.job_id, JobSkill.skill, JobSkill.required)
        .where(JobSkill.job_id.in_(job_ids))
        .order_by(JobSkill.job_id, JobSkill.required.desc(), JobSkill.id)
    ).all()
    for job_id, skill, _required in rows:
        result.setdefault(job_id, []).append(skill)
    return result


def save_job(job: Job, note: str | None) -> SavedJob:
    saved = db.session.execute(db.select(SavedJob).filter_by(job_id=job.id)).scalar_one_or_none()
    if saved is None:
        saved = SavedJob(job_id=job.id, saved_at=utcnow())
        db.session.add(saved)
    saved.note = note.strip() if note and note.strip() else None
    db.session.commit()
    return saved


def unsave_job(job: Job) -> bool:
    saved = db.session.execute(db.select(SavedJob).filter_by(job_id=job.id)).scalar_one_or_none()
    if saved is None:
        return False
    db.session.delete(saved)
    db.session.commit()
    return True


def facets(limit: int = 50) -> dict[str, list[dict[str, object]]]:
    """Value counts for filter dropdowns (active, non-duplicate jobs only)."""
    visible = (Job.is_active.is_(True), Job.duplicate_of_id.is_(None))

    def counts(column) -> list[dict[str, object]]:
        rows = db.session.execute(
            db.select(column, func.count(Job.id))
            .where(*visible, column.is_not(None))
            .group_by(column)
            .order_by(func.count(Job.id).desc(), column)
            .limit(limit)
        ).all()
        return [{"value": value, "count": count} for value, count in rows]

    sources = db.session.execute(
        db.select(JobSource.key, JobSource.name, func.count(Job.id))
        .join(Job, Job.source_id == JobSource.id)
        .where(*visible)
        .group_by(JobSource.key, JobSource.name)
        .order_by(JobSource.name)
    ).all()

    skills = db.session.execute(
        db.select(JobSkill.skill, func.count(func.distinct(JobSkill.job_id)))
        .join(Job, Job.id == JobSkill.job_id)
        .where(*visible)
        .group_by(JobSkill.skill)
        .order_by(func.count(func.distinct(JobSkill.job_id)).desc(), JobSkill.skill)
        .limit(limit)
    ).all()

    return {
        "cities": counts(Job.city),
        "companies": counts(Job.company_name),
        "skills": [{"value": skill, "count": count} for skill, count in skills],
        "sources": [{"value": key, "label": name, "count": count} for key, name, count in sources],
    }
