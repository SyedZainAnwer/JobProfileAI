from __future__ import annotations

import json
import sqlite3
from collections.abc import Callable
from pathlib import Path
from typing import Any

import httpx
import pytest
from sqlalchemy import event
from sqlalchemy.engine import Engine

from app import create_app
from app.collectors.http import HttpClient
from app.config import Settings
from app.extensions import db
from app.services import auth_service, seed_service

FIXTURES = Path(__file__).parent / "fixtures"


@event.listens_for(Engine, "connect")
def _sqlite_foreign_keys(dbapi_connection, _record) -> None:
    """Enforce ON DELETE rules in SQLite like PostgreSQL does (tests only; migrations are not affected)."""
    if isinstance(dbapi_connection, sqlite3.Connection):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()


TEST_PASSWORD = "correct-horse-battery"


def load_fixture(name: str) -> Any:
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


@pytest.fixture
def settings(tmp_path) -> Settings:
    return Settings(
        APP_ENV="testing",
        SECRET_KEY="test-secret-key-that-is-long-enough-123456",
        DATABASE_URL="sqlite://",
        LOG_LEVEL="WARNING",
        DATA_DIR=str(tmp_path / "data"),
        EMBEDDINGS_ENABLED="false",
        _env_file=None,
    )


@pytest.fixture
def app(settings: Settings):
    app = create_app(settings)
    with app.app_context():
        db.create_all()
        yield app
        db.session.remove()
        db.drop_all()


@pytest.fixture
def seeded(app):
    seed_service.seed_defaults()
    return app


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def auth_client(seeded):
    """A logged-in test client that sends the CSRF header on every request."""
    auth_service.throttle.reset("127.0.0.1")
    auth_service.create_or_update_user("me@example.com", TEST_PASSWORD)
    client = seeded.test_client()
    response = client.post("/api/v1/auth/login", json={"email": "me@example.com", "password": TEST_PASSWORD})
    assert response.status_code == 200, response.json
    client.environ_base["HTTP_X_CSRF_TOKEN"] = response.json["data"]["csrf_token"]
    return client


def profile_data() -> dict[str, Any]:
    """Synthetic candidate profile (tests never use real CV data)."""
    return load_fixture("profile.json")


@pytest.fixture
def with_profile(seeded):
    from app.schemas.profile import ProfileIn
    from app.services import profile_service

    auth_service.create_or_update_user("me@example.com", TEST_PASSWORD)
    profile_service.replace_profile(ProfileIn.model_validate(profile_data()))
    return seeded


class FakeEmbedder:
    """Deterministic bag-of-words embedder: texts sharing words are similar. No model download."""

    model_name = "fake-embedder"
    dims = 64

    def encode(self, texts):
        import re
        import zlib

        from app.ai.embeddings import normalize

        vectors = []
        for text in texts:
            vector = [0.0] * self.dims
            for word in re.findall(r"[a-z0-9]+", text.lower()):
                vector[zlib.crc32(word.encode()) % self.dims] += 1.0
            vectors.append(normalize(vector) if any(vector) else [1.0] + [0.0] * (self.dims - 1))
        return vectors


Handler = Callable[[httpx.Request], httpx.Response]


def make_http(routes: dict[str, Handler | list[Handler]]) -> HttpClient:
    """HttpClient backed by an in-memory router keyed by URL path. Lists are consumed in order."""
    calls: dict[str, int] = {}

    def dispatch(request: httpx.Request) -> httpx.Response:
        key = request.url.path
        if key not in routes:
            return httpx.Response(404, json={"error": "not found"})
        handler = routes[key]
        if isinstance(handler, list):
            index = calls.get(key, 0)
            calls[key] = index + 1
            handler = handler[min(index, len(handler) - 1)]
        return handler(request)

    return HttpClient(transport=httpx.MockTransport(dispatch), sleep=lambda _: None, max_retries=2)


@pytest.fixture
def http_factory():
    """Build a zero-arg factory for sync_service from a route table."""

    def build(routes: dict[str, Handler | list[Handler]]) -> Callable[[], HttpClient]:
        return lambda: make_http(routes)

    return build


def arbeitnow_routes(pages: list[dict[str, Any]] | None = None) -> dict[str, Handler]:
    pages = pages if pages is not None else [load_fixture("arbeitnow_page1.json"), load_fixture("arbeitnow_page2.json")]

    def handler(request: httpx.Request) -> httpx.Response:
        page = int(request.url.params.get("page", "1"))
        if page <= len(pages):
            return httpx.Response(200, json=pages[page - 1])
        return httpx.Response(200, json={"data": [], "links": {"next": None}})

    return {"/api/job-board-api": handler}


def greenhouse_routes(boards: dict[str, Any]) -> dict[str, Handler]:
    routes: dict[str, Handler] = {}
    for token, payload in boards.items():
        if isinstance(payload, int):
            routes[f"/v1/boards/{token}/jobs"] = lambda _req, status=payload: httpx.Response(status)
        else:
            routes[f"/v1/boards/{token}/jobs"] = lambda _req, body=payload: httpx.Response(200, json=body)
    return routes


def make_job(**overrides: Any):
    """A synthetic job row (no collector involved)."""
    from app.extensions import db
    from app.models import Job, JobSource
    from app.normalization.text import sha256_hex
    from app.utils.time import utcnow

    source = db.session.execute(db.select(JobSource).order_by(JobSource.id).limit(1)).scalar_one()
    now = utcnow()
    fields: dict[str, Any] = {
        "source_id": source.id,
        "external_id": overrides.pop("external_id", "job-1"),
        "title": "Frontend Developer (React)",
        "company_name": "Acme Example GmbH",
        "city": "München",
        "country": "DE",
        "description_text": (
            "Your profile:\n- Strong experience with React and TypeScript\n- Kotlin knowledge\n"
            "Nice to have:\n- Next.js, Docker\nYour tasks:\n- Build user interfaces for our booking product"
        ),
        "description_language": "en",
        "first_seen_at": now,
        "last_seen_at": now,
        "raw_payload": {},
    }
    fields.update(overrides)
    fields.setdefault("title_normalized", fields["title"].lower())
    fields.setdefault("company_normalized", fields["company_name"].lower())
    fields.setdefault("fingerprint", sha256_hex(fields["title"], fields["company_name"], fields["external_id"]))
    fields.setdefault("content_hash", sha256_hex(fields["description_text"] or ""))
    job = Job(**fields)
    db.session.add(job)
    db.session.commit()
    return job
