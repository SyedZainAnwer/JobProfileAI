"""Structured content of application documents.

The same models validate generated drafts and user edits, and the exporters (DOCX, PDF) render them. Everything is
plain text: no HTML or Markdown is interpreted anywhere.
"""

from __future__ import annotations

import re
from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints, TypeAdapter

Line = Annotated[str, StringConstraints(strip_whitespace=True, max_length=300)]
Text = Annotated[str, StringConstraints(strip_whitespace=True, max_length=4000)]
Bullet = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=600)]

# "[Add your salary expectation]" – text the user still has to fill in before approving.
PLACEHOLDER = re.compile(r"\[[^\[\]\n]{3,120}\]")

SectionKind = Literal["summary", "skills", "experience", "projects", "education", "languages", "custom"]


class SkillGroup(BaseModel):
    label: Line
    items: list[Line] = Field(default_factory=list, max_length=40)


class CvEntry(BaseModel):
    title: Line  # role, degree or project name
    subtitle: Line | None = None  # company or institution
    meta: Line | None = None  # dates and location
    bullets: list[Bullet] = Field(default_factory=list, max_length=12)
    tags: list[Line] = Field(default_factory=list, max_length=30)  # technologies


class CvSection(BaseModel):
    kind: SectionKind
    heading: Line
    text: Text | None = None
    groups: list[SkillGroup] = Field(default_factory=list, max_length=12)
    entries: list[CvEntry] = Field(default_factory=list, max_length=30)


class CvHeader(BaseModel):
    name: Line
    headline: Line | None = None
    contact: list[Line] = Field(default_factory=list, max_length=10)


class CvContent(BaseModel):
    kind: Literal["cv"] = "cv"
    header: CvHeader
    sections: list[CvSection] = Field(default_factory=list, max_length=12)


class LetterContent(BaseModel):
    kind: Literal["cover_letter"] = "cover_letter"
    sender: list[Line] = Field(default_factory=list, max_length=8)
    recipient: list[Line] = Field(default_factory=list, max_length=8)
    date: Line | None = None
    subject: Line
    salutation: Line
    paragraphs: list[Text] = Field(min_length=1, max_length=12)
    closing: Line
    signature: Line


class Answer(BaseModel):
    key: Annotated[str, StringConstraints(pattern=r"^[a-z_]{1,40}$")]
    question: Line
    answer: Text


class AnswersContent(BaseModel):
    kind: Literal["answers"] = "answers"
    answers: list[Answer] = Field(min_length=1, max_length=15)


DocumentContent = Annotated[CvContent | LetterContent | AnswersContent, Field(discriminator="kind")]
CONTENT_ADAPTER: TypeAdapter[CvContent | LetterContent | AnswersContent] = TypeAdapter(DocumentContent)


def iter_text(content: CvContent | LetterContent | AnswersContent):
    """Every user-visible string, for placeholder and fact checks."""
    if isinstance(content, CvContent):
        yield content.header.name
        yield from filter(None, [content.header.headline, *content.header.contact])
        for section in content.sections:
            yield section.heading
            if section.text:
                yield section.text
            for group in section.groups:
                yield group.label
                yield from group.items
            for entry in section.entries:
                yield from filter(None, [entry.title, entry.subtitle, entry.meta])
                yield from entry.bullets
                yield from entry.tags
    elif isinstance(content, LetterContent):
        yield from content.sender
        yield from content.recipient
        yield from filter(None, [content.date, content.subject, content.salutation])
        yield from content.paragraphs
        yield content.closing
        yield content.signature
    else:
        for answer in content.answers:
            yield answer.question
            yield answer.answer


def placeholders(content: CvContent | LetterContent | AnswersContent) -> list[str]:
    found: list[str] = []
    for text in iter_text(content):
        for match in PLACEHOLDER.findall(text):
            if match not in found:
                found.append(match)
    return found
