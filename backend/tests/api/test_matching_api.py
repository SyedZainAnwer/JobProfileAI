import json

import httpx
import pytest

from app.ai.ollama import OllamaClient
from app.extensions import db
from app.models import JobSource, RunTrigger
from app.services import matching_service, sync_service
from tests.conftest import arbeitnow_routes, profile_data


@pytest.fixture
def scored(auth_client, http_factory):
    db.session.execute(db.update(JobSource).where(JobSource.key != "arbeitnow").values(enabled=False))
    db.session.commit()
    sync_service.run_sync_now(RunTrigger.CLI, http_factory=http_factory(arbeitnow_routes()))
    assert auth_client.put("/api/v1/profile", json=profile_data()).status_code == 200
    matching_service.refresh_stale()
    return auth_client


def job_id(client, title: str) -> int:
    return next(j["id"] for j in client.get("/api/v1/jobs").json["data"] if j["title"] == title)


def test_jobs_include_match_summary_and_sort_by_score(scored):
    jobs = scored.get("/api/v1/jobs?sort=score").json["data"]
    scores = [j["match"]["score"] for j in jobs]
    assert scores == sorted(scores, reverse=True)
    first = jobs[0]
    assert set(first["match"]) == {
        "score",
        "recommendation",
        "effective_recommendation",
        "overridden",
        "coverage",
        "up_to_date",
    }
    assert first["saved"] is False
    assert isinstance(first["skills"], list)


def test_filters_by_score_skill_recommendation_and_graduate(scored):
    all_jobs = scored.get("/api/v1/jobs").json["data"]
    top = max(j["match"]["score"] for j in all_jobs)
    assert len(scored.get(f"/api/v1/jobs?min_score={top}").json["data"]) >= 1
    assert scored.get("/api/v1/jobs?min_score=101").status_code == 422

    react = scored.get("/api/v1/jobs?skill=react").json["data"]
    assert react and all("React" in j["skills"] for j in react)

    rec = all_jobs[0]["match"]["effective_recommendation"]
    assert all(
        j["match"]["effective_recommendation"] == rec
        for j in scored.get(f"/api/v1/jobs?recommendation={rec}").json["data"]
    )

    graduate = scored.get("/api/v1/jobs?graduate_friendly=true").json["data"]
    assert "Junior Software Engineer" in {j["title"] for j in graduate}

    facets = scored.get("/api/v1/jobs/facets").json["data"]
    assert any(f["value"] == "React" for f in facets["skills"])


def test_match_detail(scored):
    jid = job_id(scored, "Frontend Developer (m/w/d) React")
    data = scored.get(f"/api/v1/jobs/{jid}/match").json["data"]
    assert data["job_id"] == jid
    assert data["analysis"]["method"] == "rules"
    assert "React" in data["analysis"]["requirements"]["required_skills"]
    assert data["breakdown"]["summary"]
    assert data["ai_explanation"] is None
    assert data["override"] == {"recommendation": None, "note": None, "at": None}


def test_match_without_profile(auth_client, http_factory):
    db.session.execute(db.update(JobSource).where(JobSource.key != "arbeitnow").values(enabled=False))
    db.session.commit()
    sync_service.run_sync_now(RunTrigger.CLI, http_factory=http_factory(arbeitnow_routes()))
    jid = auth_client.get("/api/v1/jobs").json["data"][0]["id"]
    response = auth_client.get(f"/api/v1/jobs/{jid}/match")
    assert response.status_code == 404
    assert response.json["error"]["code"] == "no_profile"


def test_override_and_clear(scored):
    jid = job_id(scored, "Junior Software Engineer")
    data = scored.patch(f"/api/v1/jobs/{jid}/match", json={"recommendation": "low", "note": "Not interested"}).json[
        "data"
    ]
    assert data["effective_recommendation"] == "low"
    assert data["override"]["note"] == "Not interested"
    listed = next(j for j in scored.get("/api/v1/jobs").json["data"] if j["id"] == jid)
    assert listed["match"]["overridden"] is True
    data = scored.patch(f"/api/v1/jobs/{jid}/match", json={"recommendation": None}).json["data"]
    assert data["effective_recommendation"] == data["recommendation"]


def test_save_and_unsave(scored):
    jid = job_id(scored, "Junior Software Engineer")
    assert scored.put(f"/api/v1/jobs/{jid}/saved", json={"note": "apply in January"}).status_code == 200
    saved = scored.get("/api/v1/jobs?saved=true").json["data"]
    assert [j["id"] for j in saved] == [jid] and saved[0]["saved"] is True
    assert scored.get(f"/api/v1/jobs/{jid}").json["data"]["saved"] is True
    assert scored.delete(f"/api/v1/jobs/{jid}/saved").json["data"] == {"removed": True}
    assert scored.get("/api/v1/jobs?saved=true").json["data"] == []
    assert scored.put("/api/v1/jobs/99999/saved", json={}).status_code == 404


def ollama(monkeypatch, handler):
    monkeypatch.setattr(
        matching_service,
        "ollama_client",
        lambda: OllamaClient("http://localhost:11434", "test-model", transport=httpx.MockTransport(handler)),
    )


def test_analyze_with_mocked_llm(scored, monkeypatch):
    jid = job_id(scored, "Frontend Developer (m/w/d) React")
    requests: list[dict] = []

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        requests.append(body)
        if body["format"]["title"] == "LlmRequirements":
            content = {"required_skills": ["React", "Haskell"], "optional_skills": [], "languages": []}
        else:
            content = {
                "summary": "Your React experience fits this role.",
                "reasons_to_apply": ["React"],
                "reasons_to_hesitate": [],
                "suggested_next_step": "Tailor your CV.",
            }
        return httpx.Response(200, json={"message": {"content": json.dumps(content)}})

    ollama(monkeypatch, handler)
    response = scored.post(f"/api/v1/jobs/{jid}/analyze", json={})
    assert response.status_code == 200, response.json
    data = response.json["data"]
    assert data["analysis"]["method"] == "llm"
    assert data["analysis"]["requirements"]["required_skills"] == ["React"]  # "Haskell" is not in the posting
    assert data["ai_explanation"]["summary"] == "Your React experience fits this role."
    assert data["ai_explanation"]["model"] == "test-model"
    assert data["ai_explanation_outdated"] is False
    # The job description goes only into the analysis prompt, inside untrusted-data tags.
    assert "<job_posting>" in requests[0]["messages"][1]["content"]
    assert "<job_posting>" not in requests[1]["messages"][1]["content"]


def test_analyze_when_ollama_is_down(scored, monkeypatch):
    def refuse(request):
        raise httpx.ConnectError("refused")

    ollama(monkeypatch, refuse)
    jid = job_id(scored, "Junior Software Engineer")
    response = scored.post(f"/api/v1/jobs/{jid}/analyze", json={})
    assert response.status_code == 503
    assert response.json["error"]["code"] == "llm_unavailable"
    # Nothing was lost: the rule-based match is still there.
    assert scored.get(f"/api/v1/jobs/{jid}/match").json["data"]["analysis"]["method"] == "rules"


def test_analyze_with_invalid_json(scored, monkeypatch):
    ollama(monkeypatch, lambda request: httpx.Response(200, json={"message": {"content": "{not json"}}))
    jid = job_id(scored, "Junior Software Engineer")
    response = scored.post(f"/api/v1/jobs/{jid}/analyze", json={"requirements": True, "explanation": False})
    assert response.status_code == 502
    assert response.json["error"]["code"] == "llm_invalid_output"


def test_matching_status_and_ai_status(scored, monkeypatch):
    status = scored.get("/api/v1/matching/status").json["data"]
    assert status["profile_exists"] is True and status["pending_jobs"] == 0
    assert status["embeddings"]["enabled"] is False

    ollama(monkeypatch, lambda request: httpx.Response(200, json={"models": [{"name": "other:latest"}]}))
    ai = scored.get("/api/v1/ai/status").json["data"]
    assert ai["llm"]["available"] is False
    assert "ollama pull test-model" in ai["llm"]["detail"]


def test_matching_settings(scored):
    assert scored.get("/api/v1/settings/matching").json["data"]["weights"]["technical"] == 35
    bad = {
        "weights": {
            "technical": 50,
            "experience": 25,
            "education": 15,
            "location_language": 15,
            "salary_employment": 10,
        }
    }
    assert scored.put("/api/v1/settings/matching", json=bad).status_code == 422
    good = {
        "weights": {
            "technical": 40,
            "experience": 20,
            "education": 15,
            "location_language": 15,
            "salary_employment": 10,
        }
    }
    assert scored.put("/api/v1/settings/matching", json=good).status_code == 200
    assert scored.get("/api/v1/matching/status").json["data"]["pending_jobs"] > 0
