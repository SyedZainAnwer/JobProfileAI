import pytest

from app.extensions import db
from app.models import Job, JobSource, RunTrigger, WorkMode
from app.services import sync_service
from tests.conftest import arbeitnow_routes


@pytest.fixture
def with_jobs(auth_client, http_factory):
    db.session.execute(db.update(JobSource).where(JobSource.key != "arbeitnow").values(enabled=False))
    db.session.commit()
    sync_service.run_sync_now(RunTrigger.CLI, http_factory=http_factory(arbeitnow_routes()))
    return auth_client


def test_list_jobs_with_pagination_meta(with_jobs):
    response = with_jobs.get("/api/v1/jobs?page_size=2")
    assert response.status_code == 200
    body = response.json
    assert len(body["data"]) == 2
    assert body["meta"] == {"page": 1, "page_size": 2, "total": 3, "total_pages": 2}


def test_missing_values_are_null_not_invented(with_jobs):
    jobs = with_jobs.get("/api/v1/jobs").json["data"]
    remote = next(j for j in jobs if j["title"] == "Junior Software Engineer")
    assert remote["salary"] is None
    assert remote["published_at"] is None
    assert remote["country"] is None
    # Jobs without a publication date sort last.
    assert jobs[-1]["id"] == remote["id"]


@pytest.mark.parametrize(
    ("query", "expected_titles"),
    [
        ("city=Munich", {"Frontend Developer (m/w/d) React"}),
        ("city=ingolstadt", {"Fullstack Entwickler Python / React (w/m/d)"}),
        ("work_mode=remote", {"Junior Software Engineer"}),
        ("q=flask", {"Fullstack Entwickler Python / React (w/m/d)"}),
        ("company=Musterfirma", {"Fullstack Entwickler Python / React (w/m/d)"}),
        ("language=de", {"Fullstack Entwickler Python / React (w/m/d)"}),
        ("seniority=junior", {"Frontend Developer (m/w/d) React", "Junior Software Engineer"}),
        ("source=arbeitnow&q=100%25", set()),
    ],
)
def test_filters(with_jobs, query, expected_titles):
    data = with_jobs.get(f"/api/v1/jobs?{query}").json["data"]
    assert {job["title"] for job in data} == expected_titles


def test_invalid_query_returns_422(with_jobs):
    response = with_jobs.get("/api/v1/jobs?page_size=1000&work_mode=moon")
    assert response.status_code == 422
    locations = {tuple(d["loc"]) for d in response.json["error"]["details"]}
    assert ("page_size",) in locations and ("work_mode",) in locations


def test_inactive_and_duplicate_jobs_hidden_by_default(with_jobs):
    job = db.session.query(Job).filter_by(work_mode=WorkMode.REMOTE).one()
    job.is_active = False
    db.session.commit()
    assert with_jobs.get("/api/v1/jobs").json["meta"]["total"] == 2
    assert with_jobs.get("/api/v1/jobs?include_inactive=true").json["meta"]["total"] == 3


def test_job_detail_and_404(with_jobs):
    job_id = with_jobs.get("/api/v1/jobs").json["data"][0]["id"]
    detail = with_jobs.get(f"/api/v1/jobs/{job_id}").json["data"]
    assert detail["description_text"]
    assert detail["source"] == {"key": "arbeitnow", "name": "Arbeitnow"}
    assert "raw_payload" not in detail

    missing = with_jobs.get("/api/v1/jobs/999999")
    assert missing.status_code == 404
    assert missing.json["error"]["code"] == "not_found"


def test_facets(with_jobs):
    facets = with_jobs.get("/api/v1/jobs/facets").json["data"]
    assert {c["value"] for c in facets["cities"]} == {"München", "Ingolstadt"}
    assert facets["sources"] == [{"value": "arbeitnow", "label": "Arbeitnow", "count": 3}]
