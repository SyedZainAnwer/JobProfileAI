"""Arbeitnow public job board API.

Endpoint: GET https://www.arbeitnow.com/api/job-board-api?page=N  (no key required)
Item fields (verified 2026-12): slug, company_name, title, description (HTML, sometimes
entity-escaped), remote (bool), url, tags[], job_types[], location (str), created_at (unix seconds).
Terms of use (arbeitnow.com/terms §11) require a link back to Arbeitnow.com, shown in the UI.
"""

from __future__ import annotations

import logging
from collections.abc import Iterator
from typing import Any

from pydantic import BaseModel, Field

from app.collectors.base import BaseCollector, CollectorError, parse_unix_timestamp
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

API_URL = "https://www.arbeitnow.com/api/job-board-api"


class ArbeitnowConfig(BaseModel):
    max_pages: int = Field(default=10, ge=1, le=50)


class ArbeitnowCollector(BaseCollector):
    key = "arbeitnow"
    display_name = "Arbeitnow"
    config_model = ArbeitnowConfig

    def fetch(self) -> Iterator[dict[str, Any]]:
        previous_ids: set[str] | None = None
        for page in range(1, self.config.max_pages + 1):
            try:
                payload = self.http.get_json(API_URL, params={"page": page})
            except HttpRequestError as exc:
                if page == 1:
                    raise CollectorError(f"Arbeitnow request failed: {exc}") from exc
                # Keep what we already have; the run is marked partial.
                self.stats.record_failure(f"page {page}: {exc}")
                return

            items = payload.get("data") if isinstance(payload, dict) else None
            if not isinstance(items, list):
                if page == 1:
                    raise CollectorError("Arbeitnow returned an unexpected response format")
                self.stats.record_failure(f"page {page}: unexpected response format")
                return
            if not items:
                return

            ids = {str(item.get("slug")) for item in items if isinstance(item, dict)}
            if previous_ids is not None and ids == previous_ids:
                return  # provider ignores ?page: stop instead of re-reading the same page
            previous_ids = ids

            for item in items:
                if isinstance(item, dict):
                    yield item

            links = payload.get("links")
            if isinstance(links, dict) and "next" in links and not links["next"]:
                return

    def normalize(self, raw: dict[str, Any]) -> NormalizedJob:
        slug = raw.get("slug")
        title = raw.get("title")
        company = raw.get("company_name")
        if not slug or not title or not company:
            raise ValueError("listing is missing slug, title or company")

        description_html = raw.get("description") or None
        description_text = html_to_text(description_html)
        location_raw = (raw.get("location") or "").strip() or None
        location = parse_location(location_raw)
        tags = [str(t) for t in raw.get("tags") or [] if t]
        job_types = [str(t) for t in raw.get("job_types") or [] if t]
        remote_flag = raw.get("remote") if isinstance(raw.get("remote"), bool) else None

        return NormalizedJob(
            external_id=str(slug),
            title=str(title),
            company_name=str(company),
            location_raw=location_raw,
            city=location.city,
            region=location.region,
            country=location.country,
            work_mode=classify_work_mode(
                remote_flag=remote_flag,
                title=str(title),
                location=location_raw,
                tags=tags + job_types,
                description=description_text,
            ),
            employment_type=classify_employment_type(title=str(title), job_types=job_types),
            seniority=classify_seniority(title=str(title), job_types=job_types),
            description_html=description_html,
            description_text=description_text,
            description_language=detect_language(description_text),
            tags=tags,
            application_url=raw.get("url") or None,
            published_at=parse_unix_timestamp(raw.get("created_at")),
            raw_payload={k: v for k, v in raw.items() if k != "description"},
        )
