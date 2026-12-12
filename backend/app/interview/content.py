"""Structure of an interview preparation. Stored as JSON; your notes are stored next to it, keyed by question."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

Category = Literal["introduction", "motivation", "experience", "role", "technical", "gap", "behavioural"]


class PrepQuestion(BaseModel):
    key: str = Field(max_length=120)
    category: Category
    question: str = Field(max_length=500)
    reason: str = Field(max_length=500)  # why an interviewer may ask it, from the job or your profile
    talking_points: list[str] = Field(default_factory=list, max_length=6)
    sample_answer: str | None = Field(default=None, max_length=2000)  # AI-written, fact-checked; None without AI


class PrepGap(BaseModel):
    skill: str
    required: bool
    related: str | None = None  # a skill in your profile that is related to it
    suggestion: str


class PrepContent(BaseModel):
    job_title: str
    company: str
    questions: list[PrepQuestion]
    gaps: list[PrepGap]
    questions_to_ask: list[str]
