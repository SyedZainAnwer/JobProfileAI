from __future__ import annotations

from datetime import UTC, date, datetime, timedelta

import pytest

from app.extensions import db
from app.models import (
    AnalysisMethod,
    ApplicationStatus,
    JobAnalysis,
    JobMatch,
    JobSkill,
    Recommendation,
    SavedJob,
    WorkMode,
)
from app.services import application_service, dashboard_service
from tests.conftest import make_job

NOW = datetime(2026, 6, 15, 12, 0, tzinfo=UTC)
S = ApplicationStatus


def scored_job(n: int, title: str, skills: list[str], rec: Recommendation, **fields):
    job = make_job(external_id=f"job-{n}", title=title, first_seen_at=fields.pop("first_seen_at", NOW), **fields)
    analysis = JobAnalysis(
        job_id=job.id, job_content_hash="x", method=AnalysisMethod.RULES, version="1", analyzed_at=NOW
    )
    db.session.add(analysis)
    db.session.flush()
    for skill in skills:
        db.session.add(JobSkill(analysis_id=analysis.id, job_id=job.id, skill=skill, required=True))
    db.session.add(
        JobMatch(
            job_id=job.id,
            inputs_hash="x",
            job_content_hash="x",
            profile_signature="x",
            overall_score=80,
            coverage=1.0,
            recommendation=rec,
            computed_at=NOW,
        )
    )
    db.session.commit()
    return job


def application(title: str, status: ApplicationStatus, applied_on: date | None = None):
    app_ = application_service.create_manual(
        company="Example AG", job_title=title, job_url=None, description=None, status=status
    )
    if applied_on:
        app_.applied_on = applied_on
    db.session.commit()
    return app_


@pytest.fixture
def data(with_profile):
    with with_profile.app_context():
        jobs = [
            scored_job(1, "Full Stack Developer", ["React", "TypeScript", "GraphQL"], Recommendation.STRONG),
            scored_job(2, "Fullstack Engineer", ["React", "GraphQL"], Recommendation.GOOD, city="Berlin"),
            scored_job(3, "Full-Stack Developer", ["TypeScript", "GraphQL"], Recommendation.GOOD),
            scored_job(
                4, "Backend Developer", ["Java"], Recommendation.LOW, city=None, work_mode=WorkMode.REMOTE,
                first_seen_at=NOW - timedelta(days=20),
            ),
        ]  # fmt: skip
        db.session.add(SavedJob(job_id=jobs[0].id, saved_at=NOW))
        db.session.commit()
        today = NOW.date()
        application("Frontend Developer", S.TECHNICAL_INTERVIEW, today - timedelta(days=10))
        application("Frontend Engineer", S.APPLIED, today - timedelta(days=3))
        application("Backend Developer", S.REJECTED, today - timedelta(days=40))
        old = application("Backend Engineer", S.APPLIED, today - timedelta(days=200))
        draft = application("Data Engineer", S.INTERESTED)
        draft.created_at = NOW - timedelta(days=1)
        application_service.add_reminder(old, "Ping", NOW)
        yield with_profile


def test_job_stats(data):
    with data.app_context():
        jobs = dashboard_service.job_stats(NOW)
    assert jobs == {
        "active": 4,
        "new_this_week": 3,
        "scored": 4,
        "good_matches": 3,
        "strong_matches": 1,
        "saved": 1,
        "awaiting_review": 2,
        "graduate_friendly": 0,
    }


def test_override_wins_and_inactive_jobs_are_ignored(data):
    with data.app_context():
        match = db.session.execute(db.select(JobMatch).order_by(JobMatch.id).limit(1)).scalar_one()
        match.recommendation_override = Recommendation.LOW
        match.job.is_active = False
        db.session.commit()
        jobs = dashboard_service.job_stats(NOW)
    assert jobs["active"] == 3 and jobs["good_matches"] == 2 and jobs["strong_matches"] == 0


def test_application_stats_respect_range(data):
    with data.app_context():
        recent = dashboard_service.stats("30d", now=NOW)
        everything = dashboard_service.stats("all", now=NOW)
    apps = recent["applications"]
    assert recent["since"] == (NOW.date() - timedelta(days=29)).isoformat()
    assert apps["total"] == 3 and apps["submitted"] == 2
    assert apps["responses"] == 1 and apps["interviews"] == 1 and apps["response_rate"] == 0.5
    every = everything["applications"]
    assert every["total"] == 5 and every["submitted"] == 4 and every["rejections"] == 1
    assert every["responses"] == 2  # the rejection is a response, the interview is too
    assert every["offer_rate"] == 0.0


def test_charts(data):
    with data.app_context():
        result = dashboard_service.stats("90d", now=NOW)
    charts = result["charts"]
    over_time = charts["applications_over_time"]
    assert over_time["interval"] == "week"
    assert sum(p["submitted"] for p in over_time["points"]) == 3
    assert date.fromisoformat(over_time["points"][0]["period"]).weekday() == 0
    statuses = {r["status"]: r["count"] for r in charts["status_distribution"]}
    assert len(statuses) == len(ApplicationStatus) and statuses["interested"] == 1
    assert [s["count"] for s in charts["funnel"]] == [3, 2, 1, 0]
    assert charts["applications_by_category"][0] == {
        "category": "frontend", "label": "Frontend", "total": 2, "submitted": 2, "responses": 1, "interviews": 1,
    }  # fmt: skip
    locations = {r["label"]: r["count"] for r in charts["jobs_by_location"]}
    assert locations == {"München": 2, "Berlin": 1, "Remote": 1}
    tech = {t["skill"]: t for t in charts["top_technologies"]}
    assert tech["GraphQL"]["jobs"] == 3 and tech["GraphQL"]["status"] == "missing"
    assert tech["React"]["status"] == "have"
    assert charts["top_technologies"][0]["skill"] == "GraphQL"


def test_all_time_uses_months_for_long_spans(data):
    with data.app_context():
        over_time = dashboard_service.stats("all", now=NOW)["charts"]["applications_over_time"]
    assert over_time["interval"] == "month"
    assert all(p["period"].endswith("-01") for p in over_time["points"])
    assert sum(p["submitted"] for p in over_time["points"]) == 4


def test_observations(data):
    with data.app_context():
        result = dashboard_service.stats("90d", now=NOW)
    ids = [o["id"] for o in result["observations"]]
    assert ids == ["reminders_due", "awaiting_review", "strongest_matches", "skill_gap:GraphQL"]
    assert "Full-stack" in result["observations"][2]["text"]


def test_empty_database(seeded):
    with seeded.app_context():
        result = dashboard_service.stats("30d", now=NOW)
    assert result["applications"]["response_rate"] is None
    assert result["jobs"]["active"] == 0
    assert len(result["charts"]["applications_over_time"]["points"]) == 6  # Mondays 05-11 .. 06-15
    assert [o["id"] for o in result["observations"]] == ["no_profile"]
