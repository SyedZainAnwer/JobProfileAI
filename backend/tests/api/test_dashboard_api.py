from __future__ import annotations

import json

import httpx

from app.ai.ollama import OllamaClient
from app.services import matching_service
from tests.conftest import make_job


def fake_ollama(monkeypatch, summary: str):
    def answer(request):
        body = json.loads(request.content)
        assert "description" not in body["messages"][1]["content"]
        return httpx.Response(200, json={"message": {"content": json.dumps({"summary": summary})}})

    monkeypatch.setattr(
        matching_service,
        "ollama_client",
        lambda: OllamaClient("http://localhost:11434", "m", transport=httpx.MockTransport(answer)),
    )


def test_stats(auth_client):
    with auth_client.application.app_context():
        make_job()
    response = auth_client.get("/api/v1/dashboard/stats?range=30d")
    assert response.status_code == 200
    data = response.json["data"]
    assert data["range"] == "30d" and data["jobs"]["active"] == 1
    assert set(data["charts"]) == {
        "applications_over_time", "status_distribution", "funnel",
        "applications_by_category", "jobs_by_location", "top_technologies",
    }  # fmt: skip
    assert auth_client.get("/api/v1/dashboard/stats?range=7d").status_code == 422


def test_requires_login(client):
    assert client.get("/api/v1/dashboard/stats").status_code == 401


def test_ai_summary_is_fact_checked(auth_client, monkeypatch):
    with auth_client.application.app_context():
        make_job()
    fake_ollama(
        monkeypatch,
        "You track 1 active job. Your response rate is 85 percent. Many jobs want Rust experience.",
    )
    response = auth_client.post("/api/v1/dashboard/insights/ai", json={"range": "90d"})
    assert response.status_code == 200, response.json
    data = response.json["data"]
    assert data["summary"] == "You track 1 active job."
    assert len(data["removed"]) == 2 and data["model"] == "m"


def test_ai_summary_unreachable(auth_client, monkeypatch):
    def refuse(request):
        raise httpx.ConnectError("refused", request=request)

    monkeypatch.setattr(
        matching_service,
        "ollama_client",
        lambda: OllamaClient("http://localhost:11434", "m", transport=httpx.MockTransport(refuse)),
    )
    response = auth_client.post("/api/v1/dashboard/insights/ai", json={})
    assert response.status_code == 503 and response.json["error"]["code"] == "llm_unavailable"
