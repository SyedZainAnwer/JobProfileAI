from __future__ import annotations

from flask_openapi3 import APIBlueprint, Tag
from sqlalchemy import text

from app.api.responses import ok
from app.extensions import db

bp = APIBlueprint("health", __name__, url_prefix="/api/v1", abp_tags=[Tag(name="health")])


@bp.get("/health")
def health():
    try:
        db.session.execute(text("SELECT 1"))
        database = "ok"
    except Exception:  # report, don't crash the health check
        db.session.rollback()
        database = "unavailable"
    status = 200 if database == "ok" else 503
    return ok({"status": "ok" if status == 200 else "degraded", "database": database}, status=status)
