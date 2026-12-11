"""Read-side queries for jobs (listing, filtering, facets)."""

from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import Select, func, or_

from app.extensions import db
from app.models import Job, JobSource
from app.normalization.location import canonical_city, city_aliases
from app.normalization.text import normalize_company
from app.schemas.jobs import JobListQuery

SORT_COLUMNS = {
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
    return query


def list_jobs(params: JobListQuery) -> Page:
    base = _filtered(db.select(Job), params)
    total = db.session.execute(_filtered(db.select(func.count(Job.id)), params)).scalar_one()

    column = SORT_COLUMNS[params.sort]
    ordering = column.asc() if params.order == "asc" else column.desc()
    query = (
        base.order_by(ordering.nulls_last(), Job.id.desc())
        .limit(params.page_size)
        .offset((params.page - 1) * params.page_size)
    )
    items = list(db.session.execute(query).unique().scalars())
    return Page(items=items, total=total, page=params.page, page_size=params.page_size)


def get_job(job_id: int) -> Job | None:
    return db.session.get(Job, job_id)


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

    return {
        "cities": counts(Job.city),
        "companies": counts(Job.company_name),
        "sources": [{"value": key, "label": name, "count": count} for key, name, count in sources],
    }
