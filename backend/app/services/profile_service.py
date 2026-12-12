"""Candidate profile: read/replace, import/export, and the derived views used by matching."""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

from app.extensions import db
from app.matching.scoring import EducationFact, ProfileSnapshot
from app.matching.semantic import ProfileChunk
from app.matching.skills import canonical_skill
from app.models import (
    CandidateProfile,
    EmploymentType,
    ProfileEducation,
    ProfileExperience,
    ProfileLanguage,
    ProfileProject,
    ProfileSkill,
    User,
)
from app.normalization.location import canonical_city
from app.normalization.text import fold, normalize_company, sha256_hex
from app.schemas.profile import ProfileIn, ProfileOut

PART_TIME_TYPES = {EmploymentType.WORKING_STUDENT, EmploymentType.PART_TIME, EmploymentType.INTERNSHIP}
PART_TIME_WEIGHT = 0.5
CONTACT_FIELDS = {"email", "phone", "links"}  # not used by matching: changing them does not rescore jobs


class NoUserError(Exception):
    pass


def get_profile() -> CandidateProfile | None:
    """The single user's profile (this is a single-user application)."""
    return db.session.execute(db.select(CandidateProfile).order_by(CandidateProfile.id).limit(1)).scalar_one_or_none()


def to_schema(profile: CandidateProfile) -> ProfileOut:
    return ProfileOut.model_validate(profile, from_attributes=True)


def replace_profile(data: ProfileIn, user_id: int | None = None) -> CandidateProfile:
    """Create or fully replace the profile (child rows are rebuilt in the submitted order)."""
    profile = get_profile()
    if profile is None:
        if user_id is None:
            user = db.session.execute(db.select(User).order_by(User.id).limit(1)).scalar_one_or_none()
            if user is None:
                raise NoUserError("Create the login user first (flask create-user).")
            user_id = user.id
        profile = CandidateProfile(user_id=user_id)
        db.session.add(profile)

    scalar_fields = set(ProfileIn.model_fields) - {"skills", "experiences", "education", "projects", "languages"}
    dumped = data.model_dump(mode="python")
    for name in scalar_fields:
        value = dumped[name]
        if name in ("work_modes", "employment_types"):
            value = [str(v) for v in value]
        setattr(profile, name, value)

    # Delete old child rows first: inserting the new ones before the orphans are removed would hit unique keys.
    profile.skills, profile.experiences, profile.education, profile.projects, profile.languages = [], [], [], [], []
    db.session.flush()
    profile.skills = [ProfileSkill(position=i, **s.model_dump()) for i, s in enumerate(data.skills)]
    profile.experiences = [ProfileExperience(position=i, **e.model_dump()) for i, e in enumerate(data.experiences)]
    profile.education = [ProfileEducation(position=i, **e.model_dump()) for i, e in enumerate(data.education)]
    profile.projects = [ProfileProject(position=i, **p.model_dump()) for i, p in enumerate(data.projects)]
    profile.languages = [ProfileLanguage(position=i, **lang.model_dump()) for i, lang in enumerate(data.languages)]
    db.session.commit()
    return profile


def import_file(path: Path) -> CandidateProfile:
    data = ProfileIn.model_validate(json.loads(path.read_text(encoding="utf-8")))
    return replace_profile(data)


def export_json(profile: CandidateProfile) -> str:
    return to_schema(profile).model_dump_json(indent=2, exclude={"updated_at"})


# --- Derived views for matching ----------------------------------------------------------------------------------


def signature(profile: CandidateProfile) -> str:
    """Stable hash of everything in the profile that matching uses."""
    return sha256_hex(to_schema(profile).model_dump_json(exclude=CONTACT_FIELDS | {"updated_at"}))


def _months(start: date, end: date) -> list[tuple[int, int]]:
    months = []
    year, month = start.year, start.month
    while (year, month) <= (end.year, end.month):
        months.append((year, month))
        month += 1
        if month > 12:
            year, month = year + 1, 1
    return months


def experience_years(experiences: list[ProfileExperience], today: date) -> float:
    """Professional experience in years: overlapping roles count once; part-time/student roles count half."""
    weight_per_month: dict[tuple[int, int], float] = {}
    for exp in experiences:
        if exp.start_date is None:
            continue
        end = today if exp.is_current or exp.end_date is None else min(exp.end_date, today)
        if end < exp.start_date:
            continue
        weight = PART_TIME_WEIGHT if exp.employment_type in PART_TIME_TYPES else 1.0
        for key in _months(exp.start_date, end):
            weight_per_month[key] = max(weight_per_month.get(key, 0.0), weight)
    return round(sum(weight_per_month.values()) / 12, 1)


def _canonical(name: str) -> str:
    return canonical_skill(name) or name.strip()


def snapshot(profile: CandidateProfile, today: date | None = None) -> ProfileSnapshot:
    today = today or date.today()
    skills: dict[str, str | None] = {}
    for skill in profile.skills:
        skills[_canonical(skill.name)] = skill.level.value if skill.level else None
    # Technologies listed on experiences/projects count as skills (level not specified) if not listed already.
    for item in [*profile.experiences, *profile.projects]:
        for tech in item.technologies:
            skills.setdefault(_canonical(tech), None)

    from app.models import LanguageLevel

    return ProfileSnapshot(
        skills=skills,
        preferred_technologies={_canonical(t) for t in profile.preferred_technologies},
        excluded_technologies={_canonical(t) for t in profile.excluded_technologies},
        excluded_companies={normalize_company(c) for c in profile.excluded_companies},
        excluded_keywords=[fold(k).strip() for k in profile.excluded_keywords],
        target_titles=list(profile.target_titles),
        preferred_cities={canonical_city(c) for c in profile.preferred_locations},
        preferred_countries=set(profile.preferred_countries),
        work_modes=set(profile.work_modes),
        willing_to_relocate=profile.willing_to_relocate,
        employment_types=set(profile.employment_types),
        salary_min=profile.salary_min,
        salary_currency=profile.salary_currency,
        languages={lang.language: LanguageLevel(lang.level) for lang in profile.languages},
        education=[
            EducationFact(level=e.degree_level, status=e.status, end_date=e.end_date, field=e.field_of_study)
            for e in profile.education
        ],
        experience_years=experience_years(profile.experiences, today),
        today=today,
    )


def chunks(profile: CandidateProfile) -> list[ProfileChunk]:
    """Short texts describing the candidate, for semantic matching."""
    result: list[ProfileChunk] = []
    if profile.headline or profile.summary:
        text = ". ".join(t for t in (profile.headline, profile.summary) if t)
        result.append(ProfileChunk(text=text[:500], display=text[:200], kind="summary"))
    for exp in profile.experiences:
        prefix = f"{exp.title} at {exp.company}"
        if exp.technologies:
            result.append(
                ProfileChunk(
                    f"{prefix}: {', '.join(exp.technologies)}",
                    f"{prefix} ({', '.join(exp.technologies)})",
                    "experience",
                )
            )
        for bullet in exp.highlights:
            result.append(ProfileChunk(f"{prefix}: {bullet}", f"{prefix}: {bullet}", "experience"))
        if not exp.highlights and not exp.technologies:
            result.append(ProfileChunk(prefix, prefix, "experience"))
    for project in profile.projects:
        parts = [project.name]
        if project.description:
            parts.append(project.description)
        if project.technologies:
            parts.append(", ".join(project.technologies))
        text = ". ".join(parts)
        result.append(ProfileChunk(f"Project: {text}"[:500], f"Project {text}"[:300], "project"))
        for bullet in project.highlights:
            result.append(
                ProfileChunk(f"Project {project.name}: {bullet}", f"Project {project.name}: {bullet}", "project")
            )
    if profile.skills:
        names = ", ".join(s.name for s in profile.skills)
        result.append(ProfileChunk(f"Skills: {names}"[:500], "Skills", "skills"))
    return result
