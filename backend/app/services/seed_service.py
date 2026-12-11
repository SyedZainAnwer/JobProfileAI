"""Idempotent seeding of job sources and default settings."""

from __future__ import annotations

from app.extensions import db
from app.models import JobSource
from app.services import settings_service

# Greenhouse board tokens verified to respond on 2026-12-11. Edit them in Settings.
DEFAULT_GREENHOUSE_BOARDS = [
    "celonis",
    "n26",
    "contentful",
    "sumup",
    "hellofresh",
    "raisin",
    "trivago",
    "helsing",
    "commercetools",
    "staffbase",
    "solarisbank",
]

DEFAULT_SOURCES = [
    {"key": "arbeitnow", "name": "Arbeitnow", "enabled": True, "config": {"max_pages": 10}},
    {
        "key": "greenhouse",
        "name": "Greenhouse job boards",
        "enabled": True,
        "config": {"boards": DEFAULT_GREENHOUSE_BOARDS},
    },
]


def seed_defaults() -> list[str]:
    """Create missing sources and settings. Existing rows are never overwritten."""
    created: list[str] = []
    for spec in DEFAULT_SOURCES:
        exists = db.session.execute(db.select(JobSource).filter_by(key=spec["key"])).scalar_one_or_none()
        if exists is None:
            db.session.add(JobSource(**spec))
            created.append(f"source:{spec['key']}")

    if settings_service._get_row(settings_service.COLLECTION_KEY) is None:
        settings_service._put(
            settings_service.COLLECTION_KEY,
            settings_service.CollectionSettings().model_dump(mode="json"),
        )
        created.append("settings:collection")

    db.session.commit()
    return created
