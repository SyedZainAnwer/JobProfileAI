from app.services import auth_service
from tests.conftest import TEST_PASSWORD


def test_protected_endpoint_requires_login(client):
    response = client.get("/api/v1/jobs")
    assert response.status_code == 401
    assert response.json["error"]["code"] == "unauthorized"


def test_health_is_public(client):
    assert client.get("/api/v1/health").json["data"]["database"] == "ok"


def test_login_me_logout(seeded):
    auth_service.throttle.reset("127.0.0.1")
    auth_service.create_or_update_user("Me@Example.com", TEST_PASSWORD)
    client = seeded.test_client()

    login = client.post("/api/v1/auth/login", json={"email": "me@example.com", "password": TEST_PASSWORD})
    assert login.status_code == 200
    token = login.json["data"]["csrf_token"]
    assert "HttpOnly" in login.headers["Set-Cookie"]

    me = client.get("/api/v1/auth/me")
    assert me.json["data"]["user"]["email"] == "me@example.com"

    assert client.post("/api/v1/auth/logout", headers={"X-CSRF-Token": token}).status_code == 200
    assert client.get("/api/v1/auth/me").status_code == 401


def test_wrong_password(seeded):
    auth_service.throttle.reset("127.0.0.1")
    auth_service.create_or_update_user("me@example.com", TEST_PASSWORD)
    response = seeded.test_client().post("/api/v1/auth/login", json={"email": "me@example.com", "password": "nope"})
    assert response.status_code == 401
    assert response.json["error"]["code"] == "invalid_credentials"


def test_login_is_throttled(seeded):
    auth_service.throttle.reset("127.0.0.1")
    client = seeded.test_client()
    for _ in range(auth_service.MAX_FAILURES):
        client.post("/api/v1/auth/login", json={"email": "x@example.com", "password": "wrong"})
    response = client.post("/api/v1/auth/login", json={"email": "x@example.com", "password": "wrong"})
    assert response.status_code == 429
    auth_service.throttle.reset("127.0.0.1")


def test_validation_error_does_not_echo_input(client):
    response = client.post("/api/v1/auth/login", json={"email": "not-an-email", "password": "secret-value"})
    assert response.status_code == 422
    assert response.json["error"]["code"] == "validation_error"
    assert "secret-value" not in response.get_data(as_text=True)
    assert "not-an-email" not in response.get_data(as_text=True)


def test_unsafe_request_without_csrf_token_is_rejected(auth_client):
    response = auth_client.post("/api/v1/jobs/sync", json={}, headers={"X-CSRF-Token": "wrong"})
    assert response.status_code == 403
    assert response.json["error"]["code"] == "csrf_failed"


def test_security_headers(client):
    response = client.get("/api/v1/health")
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["Cache-Control"] == "no-store"
