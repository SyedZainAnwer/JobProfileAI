from __future__ import annotations

from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, Field, StringConstraints

from app.interview.content import PrepContent
from app.models.enums import AnalysisMethod


class PrepGenerateBody(BaseModel):
    use_ai: bool = False


class PrepNotesBody(BaseModel):
    notes: dict[
        Annotated[str, StringConstraints(max_length=120)], Annotated[str, StringConstraints(max_length=5000)]
    ] = Field(max_length=100)


class InterviewPrepOut(BaseModel):
    application_id: int
    content: PrepContent
    notes: dict[str, str]
    warnings: list[str]
    method: AnalysisMethod
    model: str | None
    generated_at: datetime
    profile_changed: bool  # the profile changed since it was built
