from __future__ import annotations

from typing import Any

from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column

from app.extensions import db
from app.models.base import JSONType, TimestampMixin


class AppSetting(TimestampMixin, db.Model):
    """Key/value settings. Values are validated by Pydantic models in services/settings_service.py."""

    __tablename__ = "app_settings"

    id: Mapped[int] = mapped_column(primary_key=True)
    key: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    value: Mapped[dict[str, Any]] = mapped_column(JSONType, nullable=False, default=dict)
