from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel

RangeKey = Literal["30d", "90d", "365d", "all"]


class StatsQuery(BaseModel):
    range: RangeKey = "90d"


class AiSummaryBody(BaseModel):
    range: RangeKey = "90d"


class AiSummaryOut(BaseModel):
    summary: str
    removed: list[str]
    model: str
    generated_at: datetime
