from datetime import UTC, datetime, timedelta

import pytest

from tests.conftest import make_job, profile_data


@pytest.fixture
def api(auth_client):
    assert auth_client.put("/api/v1/profile", json=profile_data()).status_code == 200
    return auth_client, make_job()


def test_track_job_and_change_status(api):
    client, job = api
    created = client.post("/api/v1/applications", json={"job_id": job.id})
    assert created.status_code == 201, created.json
    app = created.json["data"]
    assert app["status"] == "interested" and app["company"] == "Acme Example GmbH"
    assert [e["event_type"] for e in app["events"]] == ["application_started"]
    assert client.get(f"/api/v1/jobs/{job.id}").json["data"]["application"] == {"id": app["id"], "status": "interested"}

    again = client.post("/api/v1/applications", json={"job_id": job.id})
    assert again.status_code == 409 and again.json["error"]["details"] == {"application_id": app["id"]}

    patched = client.patch(
        f"/api/v1/applications/{app['id']}",
        json={"status": "applied", "recruiter_name": "Sam Recruiter", "notes": "Referred by a friend"},
    )
    assert patched.status_code == 200
    data = patched.json["data"]
    assert data["status"] == "applied" and data["applied_on"] and data["recruiter_name"] == "Sam Recruiter"
    assert data["events"][0]["event_type"] == "application_submitted"
    assert {r["kind"] for r in data["reminders"]} == {"follow_up", "review"}
    assert data["next_reminder"]["kind"] == "follow_up"

    cleared = client.patch(f"/api/v1/applications/{app['id']}", json={"notes": None})
    assert cleared.json["data"]["notes"] is None and cleared.json["data"]["recruiter_name"] == "Sam Recruiter"
    bad = client.patch(f"/api/v1/applications/{app['id']}", json={"status": None})
    assert bad.status_code == 422


def test_manual_application_board_and_move(api):
    client, _ = api
    assert client.post("/api/v1/applications", json={"company": "Beta"}).status_code == 422
    first = client.post("/api/v1/applications", json={"company": "Beta AG", "job_title": "Developer"}).json["data"]
    second = client.post(
        "/api/v1/applications", json={"company": "Gamma", "job_title": "Engineer", "status": "applied"}
    ).json["data"]
    board = client.get("/api/v1/applications").json["data"]
    assert [(a["company"], a["status"]) for a in board] == [("Beta AG", "interested"), ("Gamma", "applied")]

    moved = client.post(f"/api/v1/applications/{first['id']}/move", json={"status": "applied", "position": 1})
    assert moved.status_code == 200 and moved.json["data"]["position"] == 1
    applied = client.get("/api/v1/applications?status=applied").json["data"]
    assert [a["company"] for a in applied] == ["Gamma", "Beta AG"]
    assert [a["company"] for a in client.get("/api/v1/applications?q=gam").json["data"]] == ["Gamma"]

    assert client.delete(f"/api/v1/applications/{second['id']}").status_code == 200
    assert client.get(f"/api/v1/applications/{second['id']}").status_code == 404


def test_events_and_reminders(api):
    client, _ = api
    app = client.post("/api/v1/applications", json={"company": "Beta", "job_title": "Dev"}).json["data"]
    event = client.post(
        f"/api/v1/applications/{app['id']}/events", json={"event_type": "recruiter_contacted", "note": "Phone call"}
    )
    assert event.status_code == 201 and event.json["data"]["automatic"] is False
    auto = client.post(f"/api/v1/applications/{app['id']}/events", json={"event_type": "status_changed"})
    assert auto.status_code == 422

    due = (datetime.now(UTC) - timedelta(hours=1)).isoformat()
    reminder = client.post(
        f"/api/v1/applications/{app['id']}/reminders", json={"title": "Send portfolio", "due_at": due}
    )
    assert reminder.status_code == 201
    naive = client.post(
        f"/api/v1/applications/{app['id']}/reminders", json={"title": "x", "due_at": "2026-12-20T10:00"}
    )
    assert naive.status_code == 422

    listing = client.get("/api/v1/reminders")
    assert listing.json["meta"] == {"overdue": 1}
    assert listing.json["data"][0]["application"]["company"] == "Beta"
    rid = reminder.json["data"]["id"]
    done = client.patch(f"/api/v1/reminders/{rid}", json={"done": True})
    assert done.json["data"]["done_at"]
    assert client.get("/api/v1/reminders").json["data"] == []
    assert len(client.get("/api/v1/reminders?state=done").json["data"]) == 1
    assert client.delete(f"/api/v1/reminders/{rid}").status_code == 200


def test_reminder_settings(api):
    client, _ = api
    assert client.get("/api/v1/settings/reminders").json["data"]["follow_up_days"] == 7
    body = {
        "follow_up_days": 5,
        "review_after_days": 14,
        "interview_hours_before": 2,
        "hour_of_day": 8,
        "timezone": "UTC",
    }
    assert client.put("/api/v1/settings/reminders", json=body).json["data"] == body
    bad = client.put("/api/v1/settings/reminders", json={**body, "timezone": "Nowhere/City"})
    assert bad.status_code == 422


def test_requires_login(client):
    assert client.get("/api/v1/applications").status_code == 401
