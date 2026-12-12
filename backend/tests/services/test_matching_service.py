import pytest

from app.extensions import db
from app.models import AnalysisMethod, Job, JobAnalysis, JobMatch, JobSource, Recommendation, RunTrigger
from app.schemas.profile import ProfileIn
from app.services import matching_service, profile_service, settings_service, sync_service
from app.services.settings_service import MatchingSettings, MatchingWeights
from app.tasks import scheduler
from tests.conftest import FakeEmbedder, arbeitnow_routes, make_http, profile_data


@pytest.fixture
def jobs(with_profile, monkeypatch):
    db.session.execute(db.update(JobSource).where(JobSource.key != "arbeitnow").values(enabled=False))
    db.session.commit()
    monkeypatch.setattr(sync_service, "default_http_factory", lambda: make_http(arbeitnow_routes()))
    sync_service.run_sync_now(RunTrigger.CLI)
    return list(db.session.execute(db.select(Job).where(Job.is_active.is_(True))).scalars())


def matches() -> dict[int, JobMatch]:
    return {m.job_id: m for m in db.session.execute(db.select(JobMatch)).scalars()}


def test_refresh_scores_every_visible_job_once(jobs):
    assert matching_service.status()["pending_jobs"] == len(jobs)
    assert matching_service.refresh_stale() == len(jobs)
    assert matching_service.refresh_stale() == 0
    status = matching_service.status()
    assert status["scored_jobs"] == len(jobs) and status["pending_jobs"] == 0

    analysis = db.session.execute(db.select(JobAnalysis)).scalars().first()
    assert analysis.method == AnalysisMethod.RULES
    match = next(iter(matches().values()))
    assert match.breakdown["summary"]
    assert {c["key"] for c in match.breakdown["categories"]} == {
        "technical",
        "experience",
        "education",
        "location_language",
        "salary_employment",
    }


def test_profile_or_weight_change_makes_matches_stale(jobs):
    matching_service.refresh_stale()
    data = profile_data()
    data["skills"].append({"name": "Kubernetes"})
    profile_service.replace_profile(ProfileIn.model_validate(data))
    assert matching_service.status()["pending_jobs"] == len(jobs)
    matching_service.refresh_stale()

    settings_service.save_matching_settings(
        MatchingSettings(
            weights=MatchingWeights(
                technical=50, experience=20, education=10, location_language=10, salary_employment=10
            )
        )
    )
    assert matching_service.status()["pending_jobs"] == len(jobs)


def test_changed_job_content_is_rescored(jobs):
    matching_service.refresh_stale()
    jobs[0].content_hash = "changed"
    db.session.commit()
    assert matching_service.refresh_stale() == 1


def test_no_profile_means_nothing_to_score(seeded):
    assert matching_service.refresh_stale() == 0
    assert matching_service.status()["profile_exists"] is False


def test_semantic_component_with_fake_embedder(jobs, monkeypatch):
    monkeypatch.setattr(matching_service, "embedding_id", lambda: "fake-embedder")
    monkeypatch.setattr(matching_service, "get_embedder", lambda name, enabled: FakeEmbedder())
    matching_service.refresh_stale()
    scored = list(matches().values())
    assert all(m.semantic_similarity is not None for m in scored)
    assert any(m.breakdown["relevant_experience"] for m in scored)


def test_web_process_reuses_semantic_part_or_marks_pending(jobs, monkeypatch):
    monkeypatch.setattr(matching_service, "embedding_id", lambda: "fake-embedder")
    monkeypatch.setattr(matching_service, "get_embedder", lambda name, enabled: FakeEmbedder())
    matching_service.refresh_stale()
    job = jobs[0]
    before = matches()[job.id].semantic_similarity

    # Web process: no embedder loaded, but the stored semantic value is still valid -> reused.
    match = matching_service.refresh_job(job)
    assert match.semantic_similarity == before
    assert match.profile_signature != matching_service.PENDING_SIGNATURE

    # A job without a match yet is scored, but left for the worker to complete.
    db.session.delete(match)
    db.session.commit()
    match = matching_service.refresh_job(job)
    assert match.profile_signature == matching_service.PENDING_SIGNATURE
    assert matching_service.status()["pending_jobs"] == 1


def test_override_survives_rescoring(jobs):
    matching_service.refresh_stale()
    job = jobs[0]
    matching_service.set_override(job.id, Recommendation.STRONG, "Friend works there")
    jobs[0].content_hash = "changed"
    db.session.commit()
    matching_service.refresh_stale()
    match = matches()[job.id]
    assert match.recommendation_override == Recommendation.STRONG
    assert match.effective_recommendation == Recommendation.STRONG
    assert match.override_note == "Friend works there"

    matching_service.set_override(job.id, None, None)
    assert matches()[job.id].effective_recommendation == match.recommendation


def test_worker_tick_scores_jobs_when_idle(jobs, with_profile, caplog):
    scheduler.idle_logger.reset()
    with caplog.at_level("INFO", logger="app.tasks.scheduler"):
        scheduler.tick(with_profile)
    assert any(m.startswith(f"Scored {len(jobs)} job(s)") for m in caplog.messages)
    assert matching_service.status()["pending_jobs"] == 0
