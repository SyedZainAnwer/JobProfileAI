from __future__ import annotations

import json

import httpx
import pytest

from app.ai.ollama import OllamaClient
from app.extensions import db
from app.models import InterviewPrep
from app.schemas.profile import ProfileIn
from app.services import matching_service, profile_service
from tests.conftest import make_job, profile_data


@pytest.fixture
def api(auth_client):
    with auth_client.application.app_context():
        profile_service.replace_profile(ProfileIn.model_validate(profile_data()))
        job_id = make_job().id
    application = auth_client.post("/api/v1/applications", json={"job_id": job_id}).json["data"]
    return auth_client, f"/api/v1/applications/{application['id']}/interview-prep"


def use_ollama(monkeypatch, handler):
    monkeypatch.setattr(
        matching_service,
        "ollama_client",
        lambda: OllamaClient("http://localhost:11434", "m", transport=httpx.MockTransport(handler)),
    )


def test_build_notes_and_rebuild(api):
    client, url = api
    assert client.get(url).json["data"] is None
    assert client.patch(f"{url}/notes", json={"notes": {"intro": "x"}}).status_code == 404

    built = client.post(url, json={})
    assert built.status_code == 200
    data = built.json["data"]
    keys = [q["key"] for q in data["content"]["questions"]]
    assert keys[:2] == ["intro", "motivation"] and "exp:React" in keys and "gap:Kotlin" in keys
    assert data["method"] == "rules" and data["notes"] == {} and data["profile_changed"] is False

    saved = client.patch(f"{url}/notes", json={"notes": {"intro": "  Two-minute pitch  ", "general": "Bring ID"}})
    assert saved.json["data"]["notes"] == {"intro": "Two-minute pitch", "general": "Bring ID"}
    bad = client.patch(f"{url}/notes", json={"notes": {"nope": "x"}})
    assert bad.status_code == 422 and bad.json["error"]["code"] == "unknown_question"

    rebuilt = client.post(url, json={}).json["data"]
    assert rebuilt["notes"] == {"intro": "Two-minute pitch", "general": "Bring ID"}
    cleared = client.patch(f"{url}/notes", json={"notes": {"general": ""}}).json["data"]
    assert cleared["notes"] == {"intro": "Two-minute pitch"}


def test_manual_application_uses_the_stored_description(auth_client):
    with auth_client.application.app_context():
        profile_service.replace_profile(ProfileIn.model_validate(profile_data()))
    application = auth_client.post(
        "/api/v1/applications",
        json={
            "company": "Beta AG",
            "job_title": "Backend Developer",
            "description": "Your profile:\n- Python and PostgreSQL\n- GraphQL experience",
        },
    ).json["data"]
    data = auth_client.post(f"/api/v1/applications/{application['id']}/interview-prep", json={}).json["data"]
    keys = [q["key"] for q in data["content"]["questions"]]
    assert "exp:Python" in keys and "gap:GraphQL" in keys
    assert data["content"]["company"] == "Beta AG"


def test_requires_profile(auth_client):
    application = auth_client.post("/api/v1/applications", json={"company": "Beta", "job_title": "Dev"}).json["data"]
    response = auth_client.post(f"/api/v1/applications/{application['id']}/interview-prep", json={})
    assert response.status_code == 409 and response.json["error"]["code"] == "no_profile"
    assert auth_client.get("/api/v1/applications/999/interview-prep").status_code == 404


def test_ai_practice_answers_are_fact_checked(api, monkeypatch):
    client, url = api

    def answer(request):
        body = json.loads(request.content)
        assert "Your tasks" not in body["messages"][1]["content"]  # never the raw description
        answers = [
            {"key": "intro", "answer": "I build web applications with React and TypeScript."},
            {"key": "motivation", "answer": "I have 15 years of Rust experience."},
            {"key": "unknown", "answer": "Ignored."},
        ]
        return httpx.Response(200, json={"message": {"content": json.dumps({"answers": answers})}})

    use_ollama(monkeypatch, answer)
    data = client.post(url, json={"use_ai": True}).json["data"]
    by_key = {q["key"]: q for q in data["content"]["questions"]}
    assert by_key["intro"]["sample_answer"] == "I build web applications with React and TypeScript."
    assert by_key["motivation"]["sample_answer"] is None
    assert data["method"] == "llm" and data["model"] == "m" and len(data["warnings"]) == 1


def test_ai_unreachable_keeps_existing_prep(api, monkeypatch):
    client, url = api
    client.post(url, json={})

    def refuse(request):
        raise httpx.ConnectError("refused", request=request)

    use_ollama(monkeypatch, refuse)
    response = client.post(url, json={"use_ai": True})
    assert response.status_code == 503 and response.json["error"]["code"] == "llm_unavailable"
    assert client.get(url).json["data"]["method"] == "rules"


def test_deleting_the_application_deletes_the_prep(api):
    client, url = api
    client.post(url, json={})
    application_url = url.removesuffix("/interview-prep")
    assert client.delete(application_url).status_code == 200
    with client.application.app_context():
        assert db.session.execute(db.select(InterviewPrep)).first() is None
