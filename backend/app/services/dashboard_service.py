"""Dashboard statistics. Every number here is counted from the database; nothing is estimated.

Job statistics describe the current state (active, de-duplicated jobs). Application statistics are scoped to a
date range: an application counts when it was submitted (or, if never submitted, created) inside the range.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from typing import Any

from sqlalchemy import and_, func
from sqlalchemy.orm import selectinload

from app.analytics.categories import LABELS as CATEGORY_LABELS
from app.analytics.categories import categorize
from app.extensions import db
from app.matching.skills import coverage
from app.models import (
    Application,
    ApplicationEventType,
    ApplicationStatus,
    Job,
    JobAnalysis,
    JobMatch,
    JobSkill,
    Recommendation,
    Reminder,
    SavedJob,
    WorkMode,
)
from app.services import profile_service
from app.utils.time import utcnow

RANGES = {"30d": 30, "90d": 90, "365d": 365, "all": None}
S = ApplicationStatus
SUBMITTED = {S.APPLIED, S.RECRUITER_SCREENING, S.TECHNICAL_INTERVIEW, S.FINAL_INTERVIEW, S.OFFER}
RESPONDED = {S.RECRUITER_SCREENING, S.TECHNICAL_INTERVIEW, S.FINAL_INTERVIEW, S.OFFER, S.REJECTED}
INTERVIEWED = {S.TECHNICAL_INTERVIEW, S.FINAL_INTERVIEW, S.OFFER}
INTERVIEW_EVENTS = {ApplicationEventType.INTERVIEW_SCHEDULED, ApplicationEventType.INTERVIEW_COMPLETED}
GOOD = (Recommendation.STRONG, Recommendation.GOOD)
TOP_LOCATIONS = 8
TOP_TECHNOLOGIES = 12


def _visible():
    return and_(Job.is_active.is_(True), Job.duplicate_of_id.is_(None))


def _effective_recommendation():
    return func.coalesce(JobMatch.recommendation_override, JobMatch.recommendation)


def _count(query) -> int:
    return int(db.session.execute(query).scalar() or 0)


# --- Jobs --------------------------------------------------------------------------------------------------------


def job_stats(now: datetime) -> dict[str, int]:
    visible = _visible()
    good = and_(visible, _effective_recommendation().in_([r.value for r in GOOD]))
    tracked = db.select(Application.job_id).where(Application.job_id.is_not(None))
    saved = db.select(SavedJob.job_id)
    return {
        "active": _count(db.select(func.count(Job.id)).where(visible)),
        "new_this_week": _count(
            db.select(func.count(Job.id)).where(visible, Job.first_seen_at >= now - timedelta(days=7))
        ),
        "scored": _count(db.select(func.count(JobMatch.id)).join(Job, Job.id == JobMatch.job_id).where(visible)),
        "good_matches": _count(db.select(func.count(JobMatch.id)).join(Job, Job.id == JobMatch.job_id).where(good)),
        "strong_matches": _count(
            db.select(func.count(JobMatch.id))
            .join(Job, Job.id == JobMatch.job_id)
            .where(visible, _effective_recommendation() == Recommendation.STRONG.value)
        ),
        "saved": _count(db.select(func.count(SavedJob.id))),
        "awaiting_review": _count(
            db.select(func.count(JobMatch.id))
            .join(Job, Job.id == JobMatch.job_id)
            .where(good, Job.id.not_in(saved), Job.id.not_in(tracked))
        ),
        "graduate_friendly": _count(
            db.select(func.count(JobAnalysis.id))
            .join(Job, Job.id == JobAnalysis.job_id)
            .where(visible, JobAnalysis.graduate_friendly.is_(True))
        ),
    }


def jobs_by_location() -> list[dict[str, Any]]:
    rows = db.session.execute(
        db.select(Job.city, Job.work_mode, func.count(Job.id)).where(_visible()).group_by(Job.city, Job.work_mode)
    ).all()
    counts: Counter[str] = Counter()
    for city, work_mode, n in rows:
        label = city or ("Remote" if work_mode == WorkMode.REMOTE else "Location unknown")
        counts[label] += n
    top = counts.most_common(TOP_LOCATIONS)
    rest = sum(counts.values()) - sum(n for _, n in top)
    result = [{"label": label, "count": n} for label, n in top]
    if rest:
        result.append({"label": "Other", "count": rest})
    return result


def top_technologies() -> list[dict[str, Any]]:
    """Most requested skills across active jobs, and whether your profile covers them."""
    rows = db.session.execute(
        db.select(
            JobSkill.skill,
            func.count(func.distinct(JobSkill.job_id)),
            func.count(func.distinct(JobSkill.job_id)).filter(JobSkill.required.is_(True)),
        )
        .join(Job, Job.id == JobSkill.job_id)
        .where(_visible())
        .group_by(JobSkill.skill)
        .order_by(func.count(func.distinct(JobSkill.job_id)).desc(), JobSkill.skill)
        .limit(TOP_TECHNOLOGIES)
    ).all()
    have = profile_skills() or set()
    result = []
    for skill, jobs, required in rows:
        credit, _ = coverage(skill, have)
        status = "have" if credit >= 1 else "related" if credit > 0 else "missing"
        result.append({"skill": skill, "jobs": int(jobs), "required_jobs": int(required), "status": status})
    return result


# --- Applications ------------------------------------------------------------------------------------------------


@dataclass
class AppFacts:
    application: Application
    category: str
    reached: set[ApplicationStatus]
    submitted: bool
    responded: bool
    interviewed: bool
    offer: bool
    rejected: bool
    day: date  # submission date, else creation date


@dataclass
class ApplicationData:
    since: date | None
    facts: list[AppFacts] = field(default_factory=list)


def _facts(application: Application) -> AppFacts:
    reached = {application.status} | {e.to_status for e in application.events if e.to_status}
    submitted = application.applied_on is not None or bool(reached & SUBMITTED)
    interviewed = bool(reached & INTERVIEWED) or any(e.event_type in INTERVIEW_EVENTS for e in application.events)
    return AppFacts(
        application=application,
        category=categorize(application.job_title),
        reached=reached,
        submitted=submitted,
        responded=submitted and bool(reached & RESPONDED),
        interviewed=interviewed,
        offer=S.OFFER in reached,
        rejected=application.status == S.REJECTED,
        day=application.applied_on or application.created_at.date(),
    )


def application_data(range_key: str, today: date) -> ApplicationData:
    days = RANGES[range_key]
    since = today - timedelta(days=days - 1) if days else None
    applications = db.session.execute(db.select(Application).options(selectinload(Application.events))).scalars()
    facts = [_facts(a) for a in applications]
    return ApplicationData(since=since, facts=[f for f in facts if since is None or f.day >= since])


def _rate(part: int, whole: int) -> float | None:
    return round(part / whole, 3) if whole else None


def application_stats(data: ApplicationData) -> dict[str, Any]:
    f = data.facts
    submitted = sum(x.submitted for x in f)
    responses = sum(x.responded for x in f)
    interviews = sum(x.interviewed for x in f)
    offers = sum(x.offer for x in f)
    return {
        "total": len(f),
        "submitted": submitted,
        "responses": responses,
        "interviews": interviews,
        "offers": offers,
        "rejections": sum(x.rejected for x in f),
        "active": sum(x.application.status not in (S.REJECTED, S.WITHDRAWN, S.OFFER) for x in f),
        "response_rate": _rate(responses, submitted),
        "interview_rate": _rate(interviews, submitted),
        "offer_rate": _rate(offers, submitted),
    }


def _bucket(day: date, monthly: bool) -> date:
    return day.replace(day=1) if monthly else day - timedelta(days=day.weekday())


def applications_over_time(data: ApplicationData, today: date) -> dict[str, Any]:
    """Submitted applications per week (ranges up to 90 days) or per month, with empty periods included."""
    submitted = [x.application.applied_on for x in data.facts if x.submitted and x.application.applied_on]
    start = data.since or (min(submitted) if submitted else today - timedelta(days=89))
    monthly = (today - start).days > 120
    counts = Counter(_bucket(d, monthly) for d in submitted)
    points, current = [], _bucket(start, monthly)
    while current <= today:
        points.append({"period": current.isoformat(), "submitted": counts.get(current, 0)})
        if monthly:
            current = (current.replace(day=28) + timedelta(days=4)).replace(day=1)
        else:
            current += timedelta(days=7)
    return {"interval": "month" if monthly else "week", "points": points}


def status_distribution(data: ApplicationData) -> list[dict[str, Any]]:
    counts = Counter(x.application.status for x in data.facts)
    return [{"status": s.value, "count": counts.get(s, 0)} for s in ApplicationStatus]


def funnel(stats: dict[str, Any]) -> list[dict[str, Any]]:
    return [
        {"stage": "submitted", "count": stats["submitted"]},
        {"stage": "response", "count": stats["responses"]},
        {"stage": "interview", "count": stats["interviews"]},
        {"stage": "offer", "count": stats["offers"]},
    ]


def by_category(data: ApplicationData) -> list[dict[str, Any]]:
    groups: dict[str, list[AppFacts]] = {}
    for x in data.facts:
        groups.setdefault(x.category, []).append(x)
    rows = [
        {
            "category": key,
            "label": CATEGORY_LABELS[key],
            "total": len(items),
            "submitted": sum(i.submitted for i in items),
            "responses": sum(i.responded for i in items),
            "interviews": sum(i.interviewed for i in items),
        }
        for key, items in groups.items()
    ]
    return sorted(rows, key=lambda r: (-r["total"], r["label"]))


def good_match_categories() -> list[tuple[str, list[str]]]:
    """(category, required skills) for every active job rated good or strong."""
    rows = db.session.execute(
        db.select(Job.id, Job.title)
        .join(JobMatch, JobMatch.job_id == Job.id)
        .where(_visible(), _effective_recommendation().in_([r.value for r in GOOD]))
    ).all()
    skills: dict[int, list[str]] = {}
    if rows:
        for job_id, skill in db.session.execute(
            db.select(JobSkill.job_id, JobSkill.skill).where(
                JobSkill.job_id.in_([r[0] for r in rows]), JobSkill.required.is_(True)
            )
        ).all():
            skills.setdefault(job_id, []).append(skill)
    return [(categorize(title), skills.get(job_id, [])) for job_id, title in rows]


def overdue_reminders(now: datetime) -> int:
    return _count(db.select(func.count(Reminder.id)).where(Reminder.done_at.is_(None), Reminder.due_at <= now))


def profile_skills() -> set[str] | None:
    profile = profile_service.get_profile()
    return set(profile_service.snapshot(profile).skills) if profile else None


def stats(range_key: str = "90d", *, now: datetime | None = None) -> dict[str, Any]:
    from app.analytics.insights import observations

    now = now or utcnow()
    today = now.date()
    jobs = job_stats(now)
    data = application_data(range_key, today)
    applications = application_stats(data)
    technologies = top_technologies()
    categories = by_category(data)
    charts = {
        "applications_over_time": applications_over_time(data, today),
        "status_distribution": status_distribution(data),
        "funnel": funnel(applications),
        "applications_by_category": categories,
        "jobs_by_location": jobs_by_location(),
        "top_technologies": technologies,
    }
    return {
        "range": range_key,
        "since": data.since.isoformat() if data.since else None,
        "generated_at": now.isoformat(),
        "jobs": jobs,
        "applications": applications,
        "charts": charts,
        "observations": observations(
            jobs=jobs,
            applications=applications,
            categories=categories,
            good_matches=good_match_categories(),
            overdue=overdue_reminders(now),
            have=profile_skills(),
        ),
    }
