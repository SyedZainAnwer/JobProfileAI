"""Optional practice answers from the local LLM, written in first person from your profile facts only.

Uses the same curated facts as the Application Studio (never the raw job description) and the same fact check;
sentences with unsupported skills or numbers are removed and reported.
"""

from __future__ import annotations

from datetime import date

from pydantic import BaseModel, Field

from app.ai.analysis import clean_text
from app.ai.ollama import OllamaClient
from app.interview.content import PrepContent
from app.models import CandidateProfile
from app.studio import ai as studio_ai
from app.studio.builder import JobContext
from app.studio.factcheck import clean_paragraph

ANSWERED = ("introduction", "motivation", "experience")
MAX_ANSWERS = 5


class LlmAnswer(BaseModel):
    key: str
    answer: str = Field(max_length=2000)


class LlmPractice(BaseModel):
    answers: list[LlmAnswer] = Field(max_length=MAX_ANSWERS)


def add_practice_answers(
    client: OllamaClient, content: PrepContent, profile: CandidateProfile, ctx: JobContext, today: date
) -> tuple[PrepContent, list[str]]:
    targets = [q for q in content.questions if q.category in ANSWERED][:MAX_ANSWERS]
    facts = studio_ai.facts_for(profile, ctx, today)
    allowed = studio_ai.allowed_facts(profile, facts)
    listing = "\n".join(f"- {q.key}: {q.question}" for q in targets)
    raw = client.chat_json(
        system=studio_ai.SYSTEM.format(language="English"),
        user=studio_ai._prompt(
            facts,
            "Write a short practice answer (3-5 sentences, first person, spoken style) for each interview question "
            "below, using concrete highlights from the facts. Return the given key with each answer.\n" + listing,
        ),
        schema=LlmPractice,
    )
    by_key = {q.key: q for q in targets}
    updated = content.model_copy(deep=True)
    answers = {a.key: a.answer for a in raw.answers if a.key in by_key}
    for question in updated.questions:
        if question.key in answers:
            text = clean_paragraph(clean_text(answers[question.key], 2000) or "", allowed)
            question.sample_answer = text or None
    return updated, allowed.removed
