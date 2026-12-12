"""JobPilot AI backend: Flask application factory."""

from __future__ import annotations

from datetime import timedelta

from flask_cors import CORS
from flask_openapi3 import Info, OpenAPI

from app.config import BACKEND_DIR, Settings, get_settings
from app.extensions import db, migrate
from app.utils.logging import configure_logging


def create_app(settings: Settings | None = None) -> OpenAPI:
    settings = settings or get_settings()
    configure_logging(settings.log_level)

    if not settings.secret_key or len(settings.secret_key) < 32:
        raise RuntimeError(
            "SECRET_KEY must be set to a random value of at least 32 characters. "
            "Generate one with: python -c 'import secrets; print(secrets.token_urlsafe(48))'"
        )

    from app.api.responses import validation_error_response

    app = OpenAPI(
        __name__,
        info=Info(title="JobPilot AI API", version="0.1.0"),
        validation_error_status=422,
        validation_error_callback=validation_error_response,
        doc_prefix="/api/docs",
    )
    app.config.update(
        SECRET_KEY=settings.secret_key,
        SQLALCHEMY_DATABASE_URI=settings.database_url,
        # hide_parameters: SQL errors must not log bound values (e-mails, CV content) in tracebacks.
        SQLALCHEMY_ENGINE_OPTIONS={"pool_pre_ping": True, "hide_parameters": True},
        SESSION_COOKIE_NAME="jobpilot_session",
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=settings.session_cookie_secure,
        PERMANENT_SESSION_LIFETIME=timedelta(days=7),
        MAX_CONTENT_LENGTH=1 * 1024 * 1024,
        TESTING=settings.is_testing,
    )
    app.json.sort_keys = False  # type: ignore[attr-defined]
    app.extensions["jobpilot_settings"] = settings

    db.init_app(app)
    migrate.init_app(app, db, directory=str(BACKEND_DIR / "migrations"), compare_type=True)

    if settings.cors_origins:
        CORS(app, resources={r"/api/*": {"origins": settings.cors_origins}}, supports_credentials=True)

    from app import models  # noqa: F401  (register models with SQLAlchemy metadata)
    from app.api import register_api
    from app.cli import register_cli

    register_api(app)
    register_cli(app)
    return app
