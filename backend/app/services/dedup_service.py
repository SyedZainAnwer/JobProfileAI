"""Insert-or-update of normalised jobs, with duplicate detection.

1. Same source + external_id            -> the same job: update it (never a second row).
2. Same application URL (any source)    -> duplicate.
3. Different source, same normalised company and city, and the same or a near-identical
   normalised title (fingerprint or RapidFuzz >= 95) -> duplicate.

Duplicates are stored with duplicate_of_id pointing at the canonical job; nothing is merged or
deleted, so a wrong match can be corrected later. Jobs from different cities or with different
titles are never treated as duplicates even when descriptions are similar.
"""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum

from rapidfuzz import fuzz
from sqlalchemy import or_

from app.extensions import db
from app.models import Job, JobSource
from app.normalization.models import NormalizedJob
from app.normalization.text import fold, normalize_company, normalize_title, sha256_hex

TITLE_SIMILARITY_THRESHOLD = 95


class UpsertOutcome(StrEnum):
    CREATED = "created"
    UPDATED = "updated"
    UNCHANGED = "unchanged"
    DUPLICATE = "duplicates"


def compute_fingerprint(company_normalized: str, title_normalized: str, city: str | None) -> str:
    return sha256_hex(company_normalized, title_normalized, fold(city) if city else "")


def compute_content_hash(job: NormalizedJob) -> str:
    return sha256_hex(
        job.title,
        job.company_name,
        job.location_raw,
        job.description_text,
        job.application_url,
        job.employment_type.value,
        job.work_mode.value,
        ",".join(job.tags),
        str(job.salary_min),
        str(job.salary_max),
        job.salary_currency,
        job.published_at.isoformat() if job.published_at else None,
    )


_UPDATABLE_FIELDS = (
    "title",
    "company_name",
    "company_website",
    "location_raw",
    "city",
    "region",
    "country",
    "work_mode",
    "employment_type",
    "seniority",
    "description_html",
    "description_text",
    "description_language",
    "tags",
    "salary_min",
    "salary_max",
    "salary_currency",
    "salary_period",
    "application_url",
    "published_at",
    "source_updated_at",
    "raw_payload",
)


def _apply(job: Job, data: NormalizedJob) -> None:
    for field in _UPDATABLE_FIELDS:
        setattr(job, field, getattr(data, field))
    job.title_normalized = normalize_title(data.title)
    job.company_normalized = normalize_company(data.company_name)
    job.fingerprint = compute_fingerprint(job.company_normalized, job.title_normalized, data.city)
    job.content_hash = compute_content_hash(data)


def find_duplicate(job: Job) -> Job | None:
    """Return the canonical job this new (not yet added) job duplicates, if any."""
    conditions = [Job.company_normalized == job.company_normalized]
    if job.application_url:
        conditions.append(Job.application_url == job.application_url)
    candidates = db.session.execute(
        db.select(Job).where(or_(*conditions), Job.duplicate_of_id.is_(None)).limit(500)
    ).scalars()

    for candidate in candidates:
        if job.application_url and candidate.application_url == job.application_url:
            return candidate
        if candidate.source_id == job.source_id:
            continue  # same provider, different ID: a separate vacancy
        if candidate.company_normalized != job.company_normalized:
            continue
        same_city = fold(candidate.city or "") == fold(job.city or "")
        if not same_city:
            continue
        if candidate.fingerprint == job.fingerprint:
            return candidate
        if fuzz.token_sort_ratio(candidate.title_normalized, job.title_normalized) >= TITLE_SIMILARITY_THRESHOLD:
            return candidate
    return None


def upsert_job(source: JobSource, data: NormalizedJob, now: datetime) -> UpsertOutcome:
    existing = db.session.execute(
        db.select(Job).filter_by(source_id=source.id, external_id=data.external_id)
    ).scalar_one_or_none()

    if existing is not None:
        existing.last_seen_at = now
        existing.is_active = True
        if existing.content_hash == compute_content_hash(data):
            return UpsertOutcome.UNCHANGED
        _apply(existing, data)
        return UpsertOutcome.UPDATED

    job = Job(source_id=source.id, external_id=data.external_id, first_seen_at=now, last_seen_at=now)
    _apply(job, data)
    duplicate_of = find_duplicate(job)
    if duplicate_of is not None:
        job.duplicate_of_id = duplicate_of.id
    db.session.add(job)
    db.session.flush()
    return UpsertOutcome.DUPLICATE if duplicate_of is not None else UpsertOutcome.CREATED
