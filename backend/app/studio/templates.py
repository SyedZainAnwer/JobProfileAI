"""CV templates: section order, skill grouping and how much of each section to show.

Templates only change selection and order. They never add content that is not in the profile.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from app.normalization.text import fold

SECTION_ORDER_DEFAULT = ("summary", "skills", "experience", "projects", "education", "languages")


@dataclass(frozen=True)
class CvTemplate:
    key: str
    label: str
    description: str
    section_order: tuple[str, ...]
    category_order: tuple[str, ...]  # skill categories, most important first
    max_bullets: int = 5
    max_projects: int = 3
    max_skills: int = 24


TEMPLATES: dict[str, CvTemplate] = {
    t.key: t
    for t in (
        CvTemplate(
            key="frontend",
            label="Frontend Developer",
            description="Frontend skills and UI projects first.",
            section_order=SECTION_ORDER_DEFAULT,
            category_order=("frontend", "language", "testing", "backend", "database", "devops", "tools", "practice"),
            max_projects=4,
        ),
        CvTemplate(
            key="fullstack",
            label="Full-Stack Developer",
            description="Balanced frontend and backend skills, projects across the stack.",
            section_order=SECTION_ORDER_DEFAULT,
            category_order=("language", "frontend", "backend", "database", "devops", "testing", "tools", "practice"),
        ),
        CvTemplate(
            key="software_engineer",
            label="Software Engineer",
            description="Experience first, then languages, backend and engineering practices.",
            section_order=("summary", "experience", "skills", "projects", "education", "languages"),
            category_order=("language", "backend", "database", "devops", "testing", "frontend", "practice", "tools"),
            max_projects=2,
        ),
    )
}

_FRONTEND = re.compile(r"\b(?:front[- ]?end|ui|react|angular|vue|web developer|webentwickler)")
_FULLSTACK = re.compile(r"\bfull[- ]?stack")


def suggest_template(job_title: str) -> str:
    title = fold(job_title)
    if _FULLSTACK.search(title):
        return "fullstack"
    if _FRONTEND.search(title):
        return "frontend"
    return "software_engineer"


CATEGORY_LABELS = {
    "en": {
        "language": "Programming languages",
        "frontend": "Frontend",
        "backend": "Backend",
        "database": "Databases",
        "devops": "DevOps & cloud",
        "testing": "Testing",
        "tools": "Tools",
        "practice": "Practices",
        "other": "Other",
    },
    "de": {
        "language": "Programmiersprachen",
        "frontend": "Frontend",
        "backend": "Backend",
        "database": "Datenbanken",
        "devops": "DevOps & Cloud",
        "testing": "Testing",
        "tools": "Tools",
        "practice": "Methoden",
        "other": "Sonstiges",
    },
}

SECTION_HEADINGS = {
    "en": {
        "summary": "Profile",
        "skills": "Skills",
        "experience": "Experience",
        "projects": "Projects",
        "education": "Education",
        "languages": "Languages",
    },
    "de": {
        "summary": "Profil",
        "skills": "Kenntnisse",
        "experience": "Berufserfahrung",
        "projects": "Projekte",
        "education": "Ausbildung",
        "languages": "Sprachen",
    },
}
