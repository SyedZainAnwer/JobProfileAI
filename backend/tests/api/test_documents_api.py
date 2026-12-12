import httpx
import pytest

from app.ai.ollama import OllamaClient
from app.services import matching_service
from tests.conftest import make_job, profile_data


@pytest.fixture
def studio(auth_client):
    assert auth_client.put("/api/v1/profile", json=profile_data()).status_code == 200
    return auth_client, make_job()


def test_generate_list_edit_approve_export(studio):
    client, job = studio
    response = client.post("/api/v1/documents/generate", json={"job_id": job.id, "type": "cv", "language": "de"})
    assert response.status_code == 201, response.json
    doc = response.json["data"]
    assert doc["version"] == 1 and doc["template"] == "frontend" and doc["language"] == "de"
    assert doc["job"] == {"id": job.id, "title": job.title, "company_name": "Acme Example GmbH"}
    assert doc["content"]["kind"] == "cv" and doc["profile_changed"] is False
    assert doc["placeholders"] == [] and doc["exported"] == []

    again = client.post("/api/v1/documents/generate", json={"job_id": job.id, "type": "cv"}).json["data"]
    assert again["version"] == 2
    listing = client.get(f"/api/v1/documents?job_id={job.id}&type=cv").json["data"]
    assert [d["version"] for d in listing] == [2, 1] and "content" not in listing[0]

    content = doc["content"]
    content["header"]["headline"] = "Frontend developer"
    edited = client.post(f"/api/v1/documents/{doc['id']}/versions", json={"content": content})
    assert edited.status_code == 201
    assert edited.json["data"]["version"] == 3 and edited.json["data"]["parent_id"] == doc["id"]
    assert client.get(f"/api/v1/documents/{doc['id']}").json["data"]["content"]["header"]["headline"] != (
        "Frontend developer"
    )

    approved = client.put(f"/api/v1/documents/{edited.json['data']['id']}/approval", json={"approved": True})
    assert approved.status_code == 200 and approved.json["data"]["approved_at"]

    pdf = client.get(f"/api/v1/documents/{doc['id']}/export?format=pdf")
    assert pdf.status_code == 200 and pdf.data.startswith(b"%PDF-")
    assert pdf.headers["Cache-Control"] == "no-store"
    assert "cv_Acme-Example-GmbH_v1.pdf" in pdf.headers["Content-Disposition"]
    docx = client.get(f"/api/v1/documents/{doc['id']}/export?format=docx")
    assert docx.status_code == 200 and docx.mimetype.endswith("wordprocessingml.document")
    assert client.get(f"/api/v1/documents/{doc['id']}").json["data"]["exported"] == ["docx", "pdf"]


def test_errors(studio):
    client, job = studio
    assert client.post("/api/v1/documents/generate", json={"job_id": 999, "type": "cv"}).status_code == 404
    bad = client.post("/api/v1/documents/generate", json={"job_id": job.id, "type": "poem"})
    assert bad.status_code == 422
    letter = client.post("/api/v1/documents/generate", json={"job_id": job.id, "type": "cover_letter"}).json["data"]
    approval = client.put(f"/api/v1/documents/{letter['id']}/approval", json={"approved": True})
    assert approval.status_code == 409 and approval.json["error"]["code"] == "placeholders_left"
    invalid = client.post(f"/api/v1/documents/{letter['id']}/versions", json={"content": {"kind": "cover_letter"}})
    assert invalid.status_code == 422 and invalid.json["error"]["code"] == "invalid_content"
    assert client.get("/api/v1/documents/12345").status_code == 404
    assert client.get(f"/api/v1/documents/{letter['id']}/export?format=exe").status_code == 422


def test_profile_change_is_flagged(studio):
    client, job = studio
    doc = client.post("/api/v1/documents/generate", json={"job_id": job.id, "type": "answers"}).json["data"]
    data = profile_data() | {"summary": "Changed summary."}
    assert client.put("/api/v1/profile", json=data).status_code == 200
    assert client.get(f"/api/v1/documents/{doc['id']}").json["data"]["profile_changed"] is True


def test_ai_generation_reports_unreachable_llm(studio, monkeypatch):
    client, job = studio

    def refuse(request):
        raise httpx.ConnectError("refused", request=request)

    monkeypatch.setattr(
        matching_service,
        "ollama_client",
        lambda: OllamaClient("http://localhost:11434", "m", transport=httpx.MockTransport(refuse)),
    )
    response = client.post("/api/v1/documents/generate", json={"job_id": job.id, "type": "cv", "use_ai": True})
    assert response.status_code == 503 and response.json["error"]["code"] == "llm_unavailable"
    assert client.get("/api/v1/documents").json["data"] == []


def test_templates_and_auth(studio, client):
    auth, _ = studio
    keys = [t["key"] for t in auth.get("/api/v1/documents/templates").json["data"]]
    assert keys == ["frontend", "fullstack", "software_engineer"]
    assert client.get("/api/v1/documents").status_code == 401
