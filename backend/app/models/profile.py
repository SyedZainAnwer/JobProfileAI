"""Candidate profile: the single source of truth for matching and (later) generated applications.

Only facts entered or confirmed by the user are stored here. Unknown values stay NULL.
"""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import Boolean, Date, ForeignKey, Integer, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.extensions import db
from app.models.base import JSONType, TimestampMixin, UTCDateTime, str_enum
from app.models.enums import DegreeLevel, EducationStatus, EmploymentType, LanguageLevel, SkillLevel


class CandidateProfile(TimestampMixin, db.Model):
    __tablename__ = "candidate_profiles"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)

    full_name: Mapped[str | None] = mapped_column(String(200))
    headline: Mapped[str | None] = mapped_column(String(200))
    summary: Mapped[str | None] = mapped_column(Text)
    location: Mapped[str | None] = mapped_column(String(200))
    # Contact details, only used in generated documents (never sent anywhere, never logged).
    email: Mapped[str | None] = mapped_column(String(254))
    phone: Mapped[str | None] = mapped_column(String(50))
    links: Mapped[list[str]] = mapped_column(JSONType, nullable=False, default=list)

    # Preferences used by matching.
    target_titles: Mapped[list[str]] = mapped_column(JSONType, nullable=False, default=list)
    preferred_locations: Mapped[list[str]] = mapped_column(JSONType, nullable=False, default=list)
    preferred_countries: Mapped[list[str]] = mapped_column(JSONType, nullable=False, default=list)
    work_modes: Mapped[list[str]] = mapped_column(JSONType, nullable=False, default=list)
    employment_types: Mapped[list[str]] = mapped_column(JSONType, nullable=False, default=list)
    willing_to_relocate: Mapped[bool | None] = mapped_column(Boolean)
    salary_min: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))  # yearly gross
    salary_currency: Mapped[str | None] = mapped_column(String(3))
    preferred_technologies: Mapped[list[str]] = mapped_column(JSONType, nullable=False, default=list)
    excluded_technologies: Mapped[list[str]] = mapped_column(JSONType, nullable=False, default=list)
    excluded_companies: Mapped[list[str]] = mapped_column(JSONType, nullable=False, default=list)
    excluded_keywords: Mapped[list[str]] = mapped_column(JSONType, nullable=False, default=list)
    work_authorization: Mapped[str | None] = mapped_column(String(500))
    available_from: Mapped[date | None] = mapped_column(Date)

    skills: Mapped[list[ProfileSkill]] = relationship(
        back_populates="profile", cascade="all, delete-orphan", order_by="ProfileSkill.position"
    )
    experiences: Mapped[list[ProfileExperience]] = relationship(
        back_populates="profile", cascade="all, delete-orphan", order_by="ProfileExperience.position"
    )
    education: Mapped[list[ProfileEducation]] = relationship(
        back_populates="profile", cascade="all, delete-orphan", order_by="ProfileEducation.position"
    )
    projects: Mapped[list[ProfileProject]] = relationship(
        back_populates="profile", cascade="all, delete-orphan", order_by="ProfileProject.position"
    )
    languages: Mapped[list[ProfileLanguage]] = relationship(
        back_populates="profile", cascade="all, delete-orphan", order_by="ProfileLanguage.position"
    )


class _ProfileChild:
    position: Mapped[int] = mapped_column(Integer, nullable=False, default=0)


class ProfileSkill(_ProfileChild, db.Model):
    __tablename__ = "profile_skills"
    __table_args__ = (UniqueConstraint("profile_id", "name"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    profile_id: Mapped[int] = mapped_column(ForeignKey("candidate_profiles.id", ondelete="CASCADE"), nullable=False)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    category: Mapped[str | None] = mapped_column(String(50))
    level: Mapped[SkillLevel | None] = mapped_column(str_enum(SkillLevel, "skill_level"))
    years: Mapped[Decimal | None] = mapped_column(Numeric(4, 1))

    profile: Mapped[CandidateProfile] = relationship(back_populates="skills")


class ProfileExperience(_ProfileChild, db.Model):
    __tablename__ = "profile_experiences"

    id: Mapped[int] = mapped_column(primary_key=True)
    profile_id: Mapped[int] = mapped_column(ForeignKey("candidate_profiles.id", ondelete="CASCADE"), nullable=False)
    company: Mapped[str] = mapped_column(String(200), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    location: Mapped[str | None] = mapped_column(String(200))
    employment_type: Mapped[EmploymentType | None] = mapped_column(str_enum(EmploymentType, "exp_employment_type"))
    start_date: Mapped[date | None] = mapped_column(Date)
    end_date: Mapped[date | None] = mapped_column(Date)  # NULL + is_current = ongoing
    is_current: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    highlights: Mapped[list[str]] = mapped_column(JSONType, nullable=False, default=list)
    technologies: Mapped[list[str]] = mapped_column(JSONType, nullable=False, default=list)

    profile: Mapped[CandidateProfile] = relationship(back_populates="experiences")


class ProfileEducation(_ProfileChild, db.Model):
    __tablename__ = "profile_education"

    id: Mapped[int] = mapped_column(primary_key=True)
    profile_id: Mapped[int] = mapped_column(ForeignKey("candidate_profiles.id", ondelete="CASCADE"), nullable=False)
    institution: Mapped[str] = mapped_column(String(200), nullable=False)
    degree: Mapped[str] = mapped_column(String(200), nullable=False)
    degree_level: Mapped[DegreeLevel | None] = mapped_column(str_enum(DegreeLevel, "degree_level"))
    field_of_study: Mapped[str | None] = mapped_column(String(200))
    location: Mapped[str | None] = mapped_column(String(200))
    status: Mapped[EducationStatus] = mapped_column(
        str_enum(EducationStatus, "education_status"), nullable=False, default=EducationStatus.UNKNOWN
    )
    start_date: Mapped[date | None] = mapped_column(Date)
    end_date: Mapped[date | None] = mapped_column(Date)  # expected date while in progress
    grade: Mapped[str | None] = mapped_column(String(50))
    highlights: Mapped[list[str]] = mapped_column(JSONType, nullable=False, default=list)

    profile: Mapped[CandidateProfile] = relationship(back_populates="education")


class ProfileProject(_ProfileChild, db.Model):
    __tablename__ = "profile_projects"

    id: Mapped[int] = mapped_column(primary_key=True)
    profile_id: Mapped[int] = mapped_column(ForeignKey("candidate_profiles.id", ondelete="CASCADE"), nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    role: Mapped[str | None] = mapped_column(String(200))
    description: Mapped[str | None] = mapped_column(Text)
    url: Mapped[str | None] = mapped_column(String(1000))
    technologies: Mapped[list[str]] = mapped_column(JSONType, nullable=False, default=list)
    highlights: Mapped[list[str]] = mapped_column(JSONType, nullable=False, default=list)

    profile: Mapped[CandidateProfile] = relationship(back_populates="projects")


class ProfileLanguage(_ProfileChild, db.Model):
    __tablename__ = "profile_languages"
    __table_args__ = (UniqueConstraint("profile_id", "language"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    profile_id: Mapped[int] = mapped_column(ForeignKey("candidate_profiles.id", ondelete="CASCADE"), nullable=False)
    language: Mapped[str] = mapped_column(String(50), nullable=False)  # English name, e.g. "German"
    level: Mapped[LanguageLevel] = mapped_column(str_enum(LanguageLevel, "language_level"), nullable=False)

    profile: Mapped[CandidateProfile] = relationship(back_populates="languages")


class CvDocument(db.Model):
    """An uploaded CV file. Stored under DATA_DIR with a random name; the original name is only displayed."""

    __tablename__ = "cv_documents"

    id: Mapped[int] = mapped_column(primary_key=True)
    profile_id: Mapped[int] = mapped_column(ForeignKey("candidate_profiles.id", ondelete="CASCADE"), nullable=False)
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    stored_name: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    content_type: Mapped[str] = mapped_column(String(100), nullable=False)
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    page_count: Mapped[int | None] = mapped_column(Integer)  # NULL for DOCX (no fixed pages)
    extracted_text: Mapped[str] = mapped_column(Text, nullable=False)
    is_master: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    uploaded_at: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False)
