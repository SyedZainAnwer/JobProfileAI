"""Greenhouse public job boards.

Endpoint: GET https://boards-api.greenhouse.io/v1/boards/{board_token}/jobs?content=true
No authentication for GET. `content` is entity-escaped HTML.
Privacy: job `metadata` can contain recruiter names and e-mail addresses. Only an allow-list of
non-personal fields is kept in raw_payload; metadata is never stored.
"""

from __future__ import annotations

import logging
import re
from collections.abc import Iterator
from typing import Any

from pydantic import BaseModel, Field, field_validator

from app.collectors.base import BaseCollector, CollectorError, parse_iso_datetime
from app.collectors.http import HttpRequestError
from app.normalization.classification import (
    classify_employment_type,
    classify_seniority,
    classify_work_mode,
    detect_language,
)
from app.normalization.location import parse_location
from app.normalization.models import NormalizedJob
from app.normalization.text import html_to_text

logger = logging.getLogger(__name__)

API_BASE = "https://boards-api.greenhouse.io/v1/boards"
BOARD_TOKEN_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,99}$")
_KEPT_FIELDS = (
    "id",
    "internal_job_id",
    "title",
    "updated_at",
    "first_published",
    "requisition_id",
    "absolute_url",
    "language",
    "company_name",
    "location",
)


class GreenhouseConfig(BaseModel):
    boards: list[str] = Field(default_factory=list, max_length=100)

    @field_validator("boards")
    @classmethod
    def _valid_tokens(cls, value: list[str]) -> list[str]:
        cleaned: list[str] = []
        for token in value:
            token = token.strip().lower()
            if not BOARD_TOKEN_RE.fullmatch(token):
                raise ValueError(f"invalid Greenhouse board token: {token!r}")
            if token not in cleaned:
                cleaned.append(token)
        return cleaned


class GreenhouseCollector(BaseCollector):
    key = "greenhouse"
    display_name = "Greenhouse job boards"
    config_model = GreenhouseConfig
    requires_known_country = True  # boards are global; keep only listings we can place

    def fetch(self) -> Iterator[dict[str, Any]]:
        boards: list[str] = self.config.boards
        if not boards:
            raise CollectorError("No Greenhouse board tokens configured")

        succeeded = 0
        for token in boards:
            try:
                payload = self.http.get_json(f"{API_BASE}/{token}/jobs", params={"content": "true"})
            except HttpRequestError as exc:
                self.stats.record_failure(f"{token}: {exc}")
                continue
            jobs = payload.get("jobs") if isinstance(payload, dict) else None
            if not isinstance(jobs, list):
                self.stats.record_failure(f"{token}: unexpected response format")
                continue
            succeeded += 1
            board_name: str | None = None
            for job in jobs:
                if not isinstance(job, dict):
                    continue
                if not job.get("company_name") and board_name is None:
                    board_name = self._board_name(token)
                yield {**job, "_board": token, "_board_name": board_name}

        if succeeded == 0:
            raise CollectorError("All Greenhouse boards failed: " + "; ".join(self.stats.errors))

    def _board_name(self, token: str) -> str:
        """The board's own display name (GET /v1/boards/{token}); '' if unavailable."""
        try:
            payload = self.http.get_json(f"{API_BASE}/{token}")
        except HttpRequestError as exc:
            self.stats.record_failure(f"{token} board info: {exc}")
            return ""
        name = payload.get("name") if isinstance(payload, dict) else None
        return name.strip() if isinstance(name, str) else ""

    def normalize(self, raw: dict[str, Any]) -> NormalizedJob:
        board = raw.get("_board")
        job_id = raw.get("id")
        title = raw.get("title")
        if not board or job_id is None or not title:
            raise ValueError("listing is missing board, id or title")

        company = raw.get("company_name") or raw.get("_board_name") or None
        if not company:
            raise ValueError("listing has no company name")

        location_raw = None
        location_obj = raw.get("location")
        if isinstance(location_obj, dict):
            location_raw = (location_obj.get("name") or "").strip() or None
        offices = [o.get("name") for o in raw.get("offices") or [] if isinstance(o, dict) and o.get("name")]
        if not location_raw and offices:
            location_raw = "; ".join(offices)
        location = parse_location(location_raw)

        departments = [d.get("name") for d in raw.get("departments") or [] if isinstance(d, dict) and d.get("name")]
        description_html = raw.get("content") or None
        description_text = html_to_text(description_html)
        language = raw.get("language") if raw.get("language") in {"en", "de"} else None

        return NormalizedJob(
            external_id=f"{board}:{job_id}",
            title=str(title),
            company_name=str(company),
            location_raw=location_raw,
            city=location.city,
            region=location.region,
            country=location.country,
            work_mode=classify_work_mode(
                remote_flag=None,
                title=str(title),
                location=location_raw,
                tags=[],
                description=description_text,
            ),
            employment_type=classify_employment_type(title=str(title), job_types=[]),
            seniority=classify_seniority(title=str(title), job_types=[]),
            description_html=description_html,
            description_text=description_text,
            description_language=language or detect_language(description_text),
            tags=departments,
            application_url=raw.get("absolute_url") or None,
            published_at=parse_iso_datetime(raw.get("first_published")),
            source_updated_at=parse_iso_datetime(raw.get("updated_at")),
            raw_payload={
                **{k: raw[k] for k in _KEPT_FIELDS if k in raw},
                "board": board,
                "departments": departments,
                "offices": offices,
            },
        )
