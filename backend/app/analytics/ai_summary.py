"""Optional AI-written summary of the dashboard statistics.

The model only sees aggregate numbers and skill names (no job descriptions, no CV text). Its answer passes the same
fact check as generated documents: a sentence with a number or a technology that is not in the statistics is removed.
"""

from __future__ import annotations

import json
from typing import Any

from pydantic import BaseModel, Field

from app.ai.ollama import OllamaClient
from app.studio.factcheck import AllowedFacts, clean_paragraph, numbers_in

SYSTEM = (
    "You summarise a job seeker's own search statistics in 2 to 4 short sentences of plain English. "
    "Use only the numbers and skill names in the JSON you are given; do not invent numbers, companies, salaries or "
    "market trends, and do not compute new percentages. Point out one strength and one thing to improve. "
    "Address the reader as 'you'. No lists, no headings, no links."
)
RANGE_DAYS = {"30d": 30, "90d": 90, "365d": 365}


class SummaryOut(BaseModel):
    summary: str = Field(max_length=1200)


def _percent(rate: float | None) -> int | None:
    return None if rate is None else round(rate * 100)


def facts_for_model(stats: dict[str, Any]) -> dict[str, Any]:
    apps = stats["applications"]
    charts = stats["charts"]
    return {
        "period_days": RANGE_DAYS.get(stats["range"]),
        "jobs": stats["jobs"],
        "applications": {
            **{k: apps[k] for k in ("total", "submitted", "responses", "interviews", "offers", "rejections")},
            "response_rate_percent": _percent(apps["response_rate"]),
            "interview_rate_percent": _percent(apps["interview_rate"]),
        },
        "applications_by_category": [
            {k: r[k] for k in ("label", "submitted", "responses", "interviews")}
            for r in charts["applications_by_category"]
        ],
        "most_requested_skills": [
            {"skill": t["skill"], "jobs": t["jobs"], "in_your_profile": t["status"] == "have"}
            for t in charts["top_technologies"]
        ],
        "jobs_by_location": charts["jobs_by_location"],
    }


def summarize(client: OllamaClient, stats: dict[str, Any], have: set[str]) -> dict[str, Any]:
    facts = facts_for_model(stats)
    payload = json.dumps(facts, ensure_ascii=False)
    raw = client.chat_json(system=SYSTEM, user=payload, schema=SummaryOut)
    allowed = AllowedFacts(
        skills=have | {t["skill"] for t in stats["charts"]["top_technologies"]},
        numbers=numbers_in(payload),
        languages={},
    )
    return {"summary": clean_paragraph(raw.summary, allowed), "removed": allowed.removed, "model": client.model}
