from datetime import datetime, timedelta

from app.extensions import db
from app.models import CollectionRun, RunStatus, RunTrigger
from app.services import settings_service
from app.utils.time import utcnow


def test_sync_queues_a_run_idempotently(auth_client):
    first = auth_client.post("/api/v1/jobs/sync", json={})
    assert first.status_code == 202
    assert first.json["data"]["status"] == "queued"
    assert first.json["meta"]["created"] is True

    second = auth_client.post("/api/v1/jobs/sync", json={})
    assert second.json["meta"]["created"] is False
    assert second.json["data"]["id"] == first.json["data"]["id"]
    assert db.session.query(CollectionRun).count() == 1


def test_sync_rejects_unknown_source(auth_client):
    response = auth_client.post("/api/v1/jobs/sync", json={"sources": ["linkedin"]})
    assert response.status_code == 422
    assert response.json["error"]["code"] == "unknown_source"


def test_sync_status_reports_worker_offline_without_heartbeat(auth_client):
    data = auth_client.get("/api/v1/sync/status").json["data"]
    assert data["worker"] == {"online": False, "last_heartbeat_at": None}
    assert data["latest_run"] is None


def test_sync_status_with_heartbeat_and_runs(auth_client):
    settings_service.record_heartbeat()
    auth_client.post("/api/v1/jobs/sync", json={})
    data = auth_client.get("/api/v1/sync/status").json["data"]
    assert data["worker"]["online"] is True
    assert data["active_run"]["status"] == RunStatus.QUEUED
    assert len(auth_client.get("/api/v1/sync/runs").json["data"]) == 1


def test_get_and_update_collection_settings(auth_client):
    current = auth_client.get("/api/v1/settings/collection").json["data"]
    assert current["interval_hours"] == 24
    assert "developer" in current["target_keywords"]

    updated = {**current, "interval_hours": 12, "countries": ["de", "at"], "target_keywords": [" React ", "react"]}
    response = auth_client.put("/api/v1/settings/collection", json=updated)
    assert response.status_code == 200
    assert response.json["data"]["countries"] == ["DE", "AT"]
    assert response.json["data"]["target_keywords"] == ["react"]
    assert settings_service.get_collection_settings().interval_hours == 12


def test_collection_settings_validation(auth_client):
    response = auth_client.put("/api/v1/settings/collection", json={"interval_hours": 0, "countries": ["Germany"]})
    assert response.status_code == 422


def test_list_and_update_sources(auth_client):
    sources = auth_client.get("/api/v1/sources").json["data"]
    assert [s["key"] for s in sources] == ["arbeitnow", "greenhouse"]

    response = auth_client.patch(
        "/api/v1/sources/greenhouse", json={"enabled": False, "config": {"boards": ["Celonis"]}}
    )
    assert response.status_code == 200
    assert response.json["data"]["enabled"] is False
    assert response.json["data"]["config"] == {"boards": ["celonis"]}

    bad = auth_client.patch("/api/v1/sources/greenhouse", json={"config": {"boards": ["../etc"]}})
    assert bad.status_code == 422
    assert auth_client.patch("/api/v1/sources/nope", json={"enabled": True}).status_code == 404


def test_sync_status_reports_next_scheduled_sync(auth_client):
    started = utcnow() - timedelta(hours=1)
    db.session.add(CollectionRun(trigger=RunTrigger.SCHEDULED, status=RunStatus.SUCCESS, started_at=started))
    db.session.commit()
    next_at = auth_client.get("/api/v1/sync/status").json["data"]["next_scheduled_sync_at"]
    assert datetime.fromisoformat(next_at) == started + timedelta(hours=24)

    current = auth_client.get("/api/v1/settings/collection").json["data"]
    auth_client.put("/api/v1/settings/collection", json={**current, "auto_sync_enabled": False})
    assert auth_client.get("/api/v1/sync/status").json["data"]["next_scheduled_sync_at"] is None
