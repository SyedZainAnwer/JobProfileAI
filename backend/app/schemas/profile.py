from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator, model_validator

from app.models.enums import DegreeLevel, EducationStatus, EmploymentType, LanguageLevel, SkillLevel, WorkMode

ShortText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
Bullet = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=600)]
Tag = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]


def _dedupe(values: list[str]) -> list[str]:
    seen: list[str] = []
    for value in values:
        if value.casefold() not in (s.casefold() for s in seen):
            seen.append(value)
    return seen


class SkillIn(BaseModel):
    name: Tag
    category: str | None = Field(default=None, max_length=50)
    level: SkillLevel | None = None
    years: Decimal | None = Field(default=None, ge=0, le=50)


class ExperienceIn(BaseModel):
    company: ShortText
    title: ShortText
    location: str | None = Field(default=None, max_length=200)
    employment_type: EmploymentType | None = None
    start_date: date | None = None
    end_date: date | None = None
    is_current: bool = False
    highlights: list[Bullet] = Field(default_factory=list, max_length=20)
    technologies: list[Tag] = Field(default_factory=list, max_length=40)

    @model_validator(mode="after")
    def _dates(self) -> ExperienceIn:
        if self.is_current:
            self.end_date = None
        if self.start_date and self.end_date and self.end_date < self.start_date:
            raise ValueError("end_date must not be before start_date")
        self.technologies = _dedupe(self.technologies)
        return self


class EducationIn(BaseModel):
    institution: ShortText
    degree: ShortText
    degree_level: DegreeLevel | None = None
    field_of_study: str | None = Field(default=None, max_length=200)
    location: str | None = Field(default=None, max_length=200)
    status: EducationStatus = EducationStatus.UNKNOWN
    start_date: date | None = None
    end_date: date | None = None
    grade: str | None = Field(default=None, max_length=50)
    highlights: list[Bullet] = Field(default_factory=list, max_length=10)

    @model_validator(mode="after")
    def _dates(self) -> EducationIn:
        if self.start_date and self.end_date and self.end_date < self.start_date:
            raise ValueError("end_date must not be before start_date")
        return self


class ProjectIn(BaseModel):
    name: ShortText
    role: str | None = Field(default=None, max_length=200)
    description: str | None = Field(default=None, max_length=2000)
    url: str | None = Field(default=None, max_length=1000, pattern=r"^https?://")
    technologies: list[Tag] = Field(default_factory=list, max_length=40)
    highlights: list[Bullet] = Field(default_factory=list, max_length=10)


class LanguageIn(BaseModel):
    language: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=50)]
    level: LanguageLevel

    @field_validator("language")
    @classmethod
    def _title(cls, value: str) -> str:
        return value[:1].upper() + value[1:]


class ProfileIn(BaseModel):
    """The whole profile. PUT replaces it (single user, small document)."""

    full_name: str | None = Field(default=None, max_length=200)
    headline: str | None = Field(default=None, max_length=200)
    summary: str | None = Field(default=None, max_length=3000)
    location: str | None = Field(default=None, max_length=200)
    email: str | None = Field(default=None, max_length=254, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    phone: str | None = Field(default=None, max_length=50, pattern=r"^[0-9+()./ -]{5,50}$")
    links: list[Annotated[str, StringConstraints(strip_whitespace=True, max_length=300, pattern=r"^https?://\S+$")]] = (
        Field(default_factory=list, max_length=8)
    )

    target_titles: list[Tag] = Field(default_factory=list, max_length=30)
    preferred_locations: list[Tag] = Field(default_factory=list, max_length=30)
    preferred_countries: list[str] = Field(default_factory=lambda: ["DE"], max_length=30)
    work_modes: list[WorkMode] = Field(default_factory=list, max_length=3)
    employment_types: list[EmploymentType] = Field(default_factory=list, max_length=6)
    willing_to_relocate: bool | None = None
    salary_min: Decimal | None = Field(default=None, ge=0, le=10_000_000)
    salary_currency: str | None = Field(default="EUR", pattern=r"^[A-Z]{3}$")
    preferred_technologies: list[Tag] = Field(default_factory=list, max_length=50)
    excluded_technologies: list[Tag] = Field(default_factory=list, max_length=50)
    excluded_companies: list[Tag] = Field(default_factory=list, max_length=100)
    excluded_keywords: list[Tag] = Field(default_factory=list, max_length=100)
    work_authorization: str | None = Field(default=None, max_length=500)
    available_from: date | None = None

    skills: list[SkillIn] = Field(default_factory=list, max_length=150)
    experiences: list[ExperienceIn] = Field(default_factory=list, max_length=30)
    education: list[EducationIn] = Field(default_factory=list, max_length=10)
    projects: list[ProjectIn] = Field(default_factory=list, max_length=30)
    languages: list[LanguageIn] = Field(default_factory=list, max_length=15)

    @field_validator(
        "target_titles",
        "preferred_locations",
        "preferred_technologies",
        "excluded_technologies",
        "excluded_companies",
        "excluded_keywords",
    )
    @classmethod
    def _unique(cls, value: list[str]) -> list[str]:
        return _dedupe(value)

    @field_validator("work_modes", "employment_types")
    @classmethod
    def _unique_enums(cls, value: list) -> list:
        return list(dict.fromkeys(value))

    @field_validator("preferred_countries")
    @classmethod
    def _countries(cls, value: list[str]) -> list[str]:
        codes: list[str] = []
        for code in value:
            code = code.strip().upper()
            if len(code) != 2 or not code.isalpha():
                raise ValueError(f"not an ISO 3166-1 alpha-2 country code: {code!r}")
            if code not in codes:
                codes.append(code)
        return codes

    @model_validator(mode="after")
    def _unique_children(self) -> ProfileIn:
        names = [s.name.casefold() for s in self.skills]
        if len(names) != len(set(names)):
            raise ValueError("skills must be unique")
        langs = [lang.language.casefold() for lang in self.languages]
        if len(langs) != len(set(langs)):
            raise ValueError("languages must be unique")
        return self


class ProfileOut(ProfileIn):
    model_config = ConfigDict(from_attributes=True)
    updated_at: datetime | None = None


class CvDocumentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    original_filename: str
    content_type: str
    size_bytes: int
    page_count: int | None
    is_master: bool
    uploaded_at: datetime


class CvDocumentDetailOut(CvDocumentOut):
    extracted_text: str


class CvSuggestions(BaseModel):
    """Facts found in the CV that are not in the profile yet. Nothing is added without the user's confirmation."""

    skills: list[str]
    languages: list[str]


class CvUploadOut(BaseModel):
    document: CvDocumentDetailOut
    suggestions: CvSuggestions


class CvPath(BaseModel):
    document_id: int = Field(ge=1)
