from __future__ import annotations

from flask_openapi3 import OpenAPI

from app.api.responses import register_error_handlers
from app.api.security import register_security
from app.api.v1 import (
    applications,
    auth,
    dashboard,
    documents,
    health,
    interview,
    jobs,
    matching,
    profile,
    settings,
    sync,
)


def register_api(app: OpenAPI) -> None:
    register_security(app)
    register_error_handlers(app)
    for module in (
        health,
        auth,
        jobs,
        sync,
        settings,
        profile,
        matching,
        documents,
        applications,
        dashboard,
        interview,
    ):
        app.register_api(module.bp)
