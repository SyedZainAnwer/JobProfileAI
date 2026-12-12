"""Deterministic, explainable match scoring.

Five categories (weights configurable, default 35/25/15/15/10). Each category is built from components that are
either known (score 0..100 + a status) or missing. Missing information is never scored as a mismatch: missing
components are left out, and a category without any known component is left out of the overall score. `coverage`
reports how much of the total weight was backed by information.

Status per component/category:
  confirmed  - the information is there and fits
  partial    - fits partly (e.g. degree still in progress, some skills missing)
  missing    - the job does not say
  mismatch   - the information is there and does not fit

The score ranks jobs for this candidate; it is not a probability of being hired.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from typing import Literal

from rapidfuzz import fuzz

from app.matching.requirements import JobRequirements
from app.matching.skills import coverage
from app.models.enums import (
    DEGREE_RANK,
    LANGUAGE_RANK,
    DegreeLevel,
    EducationStatus,
    EmploymentType,
    LanguageLevel,
    Recommendation,
    Seniority,
    WorkMode,
)
from app.normalization.text import fold, normalize_title

SCORING_VERSION = "score-1"

Status = Literal["confirmed", "partial", "missing", "mismatch"]
CATEGORIES = ("technical", "experience", "education", "location_language", "salary_employment")
CATEGORY_LABELS = {
    "technical": "Technical skills",
    "experience": "Relevant experience",
    "education": "Education and graduate eligibility",
    "location_language": "Location and language",
    "salary_employment": "Salary and employment preferences",
}
DEFAULT_WEIGHTS = {
    "technical": 35,
    "experience": 25,
    "education": 15,
    "location_language": 15,
    "salary_employment": 10,
}
THRESHOLDS = ((75, Recommendation.STRONG), (60, Recommendation.GOOD), (45, Recommendation.POSSIBLE))
HARD_MISMATCH_CAP = 59  # a genuine must-have mismatch caps the job at "possible"
SOFT_LANGUAGE_CAP = 74  # posting in a language you speak below B1 caps the job at "good"
STRONG_MIN_COVERAGE = 0.6  # "strong match" needs information on most of the weighted criteria
# Scores based on little information are pulled part of the way towards neutral (50): unknown is not negative,
# but it is not confirmed either. With coverage c the pull is (1 - c) * UNCERTAINTY_PULL.
NEUTRAL_SCORE = 50
UNCERTAINTY_PULL = 0.5
EXCLUSION_CAP = 39  # an excluded technology/company caps the job at "low priority"
SKILL_LEVEL_CREDIT = {"beginner": 0.6, "intermediate": 0.85, "advanced": 1.0, "expert": 1.0, None: 1.0}


# --- Inputs ------------------------------------------------------------------------------------------------------


@dataclass
class EducationFact:
    level: DegreeLevel | None
    status: EducationStatus
    end_date: date | None
    field: str | None


@dataclass
class ProfileSnapshot:
    skills: dict[str, str | None]  # canonical skill -> level (None = not specified)
    preferred_technologies: set[str]
    excluded_technologies: set[str]
    excluded_companies: set[str]  # folded
    excluded_keywords: list[str]  # folded
    target_titles: list[str]
    preferred_cities: set[str]  # canonical city names
    preferred_countries: set[str]
    work_modes: set[str]
    willing_to_relocate: bool | None
    employment_types: set[str]
    salary_min: Decimal | None
    salary_currency: str | None
    languages: dict[str, LanguageLevel]
    education: list[EducationFact]
    experience_years: float
    today: date


@dataclass
class JobFacts:
    title: str
    company_normalized: str
    description: str
    city: str | None
    country: str | None
    work_mode: WorkMode
    employment_type: EmploymentType
    seniority: Seniority
    salary_min: Decimal | None
    salary_max: Decimal | None
    salary_currency: str | None
    salary_period: str | None


@dataclass
class SemanticResult:
    similarity: float  # 0..1 calibrated relevance
    raw: float  # mean cosine similarity of the best-matching pairs
    relevant_experience: list[str] = field(default_factory=list)  # profile snippets closest to the job


# --- Output ------------------------------------------------------------------------------------------------------


@dataclass
class Component:
    key: str
    label: str
    status: Status
    score: float | None
    detail: str

    def as_dict(self) -> dict:
        return {
            "key": self.key,
            "label": self.label,
            "status": self.status,
            "score": None if self.score is None else round(self.score),
            "detail": self.detail,
        }


@dataclass
class CategoryResult:
    key: str
    weight: float
    components: list[Component]

    @property
    def known(self) -> list[Component]:
        return [c for c in self.components if c.score is not None]

    @property
    def score(self) -> float | None:
        known = self.known
        if not known:
            return None
        weights = [COMPONENT_WEIGHTS.get(c.key, 1.0) for c in known]
        return sum(c.score * w for c, w in zip(known, weights, strict=True)) / sum(weights)  # type: ignore[operator]

    @property
    def status(self) -> Status:
        score = self.score
        if score is None:
            return "missing"
        if any(c.status == "mismatch" for c in self.known) and score < 50:
            return "mismatch"
        if score >= 75:
            return "confirmed"
        return "partial" if score >= 40 else "mismatch"

    def as_dict(self) -> dict:
        score = self.score
        return {
            "key": self.key,
            "label": CATEGORY_LABELS[self.key],
            "weight": self.weight,
            "score": None if score is None else round(score),
            "status": self.status,
            "components": [c.as_dict() for c in self.components],
        }


COMPONENT_WEIGHTS = {
    "required_skills": 0.8,
    "optional_skills": 0.2,
    "seniority": 0.3,
    "years": 0.3,
    "title": 0.15,
    "semantic": 0.25,
    "preferred_technologies": 0.1,
}


@dataclass
class MatchResult:
    overall_score: int
    coverage: float
    recommendation: Recommendation
    categories: list[CategoryResult]
    matching_skills: list[dict]
    missing_skills: list[str]
    missing_optional_skills: list[str]
    concerns: list[str]
    missing_information: list[str]
    relevant_experience: list[str]
    caps: list[str]
    semantic_similarity: float | None

    def breakdown(self) -> dict:
        return {
            "version": SCORING_VERSION,
            "categories": [c.as_dict() for c in self.categories],
            "matching_skills": self.matching_skills,
            "missing_skills": self.missing_skills,
            "missing_optional_skills": self.missing_optional_skills,
            "concerns": self.concerns,
            "missing_information": self.missing_information,
            "relevant_experience": self.relevant_experience,
            "caps": self.caps,
        }


# --- Category scorers --------------------------------------------------------------------------------------------


def _skill_credit(skill: str, profile: ProfileSnapshot) -> tuple[float, str | None]:
    credit, via = coverage(skill, set(profile.skills))
    if via is not None:
        credit *= SKILL_LEVEL_CREDIT.get(profile.skills.get(via), 1.0)
    return credit, via


def score_technical(
    req: JobRequirements, profile: ProfileSnapshot, semantic: SemanticResult | None
) -> tuple[list[Component], list[dict], list[str], list[str], list[str]]:
    components: list[Component] = []
    matching: list[dict] = []
    missing: list[str] = []
    missing_optional: list[str] = []
    concerns: list[str] = []

    if req.required_skills:
        credits = []
        for skill in req.required_skills:
            credit, via = _skill_credit(skill, profile)
            credits.append(credit)
            if credit > 0:
                matching.append(
                    {"skill": skill, "via": via if via != skill else None, "required": True, "credit": credit}
                )
            else:
                missing.append(skill)
        score = 100 * sum(credits) / len(credits)
        have = sum(1 for c in credits if c > 0)
        status: Status = "confirmed" if score >= 75 else "partial" if score >= 35 else "mismatch"
        components.append(
            Component(
                "required_skills",
                "Required skills",
                status,
                score,
                f"You cover {have} of {len(credits)} required skills.",
            )
        )
    if req.optional_skills:
        credits = []
        for skill in req.optional_skills:
            credit, via = _skill_credit(skill, profile)
            credits.append(credit)
            if credit > 0:
                matching.append(
                    {"skill": skill, "via": via if via != skill else None, "required": False, "credit": credit}
                )
            else:
                missing_optional.append(skill)
        # Missing nice-to-haves are not a negative: the floor is 60.
        score = 60 + 40 * sum(credits) / len(credits)
        components.append(
            Component(
                "optional_skills",
                "Nice-to-have skills",
                "confirmed" if score >= 75 else "partial",
                score,
                f"You cover {sum(1 for c in credits if c > 0)} of {len(credits)} nice-to-have skills.",
            )
        )
    if not components:
        if semantic is not None:
            components.append(
                Component(
                    "semantic",
                    "Similarity to your skills and experience",
                    "partial",
                    100 * semantic.similarity,
                    "No specific technologies are listed; based on text similarity only.",
                )
            )
        else:
            components.append(
                Component("required_skills", "Required skills", "missing", None, "The job lists no technologies.")
            )

    job_skills = set(req.required_skills) | set(req.optional_skills)
    excluded = sorted(job_skills & profile.excluded_technologies)
    if excluded:
        concerns.append(f"Uses technologies you excluded: {', '.join(excluded)}.")
    preferred = sorted(job_skills & profile.preferred_technologies)
    if preferred and components[0].score is not None:
        components.append(
            Component(
                "preferred_technologies",
                "Preferred technologies",
                "confirmed",
                100,
                f"Uses technologies you prefer: {', '.join(preferred)}.",
            )
        )
    return components, matching, missing, missing_optional, concerns


_ROLE_REPLACEMENTS = (
    (re.compile(r"\b(full|front|back)[\s-]+(stack|end)\b"), r"\1\2"),
    (re.compile(r"\bsoftware(?:entwickler|developer|engineer)\w*"), "software developer"),
    (re.compile(r"\b(?:entwickler\w*|engineer|ingenieur\w*|programmer|programmierer\w*)\b"), "developer"),
    (re.compile(r"\b(?:web)?(frontend|backend|fullstack)(?:entwickler\w*)\b"), r"\1 developer"),
)


def role_text(title: str) -> str:
    """Normalised role words so 'Fullstack-Entwickler' and 'Full-Stack Developer' compare equal."""
    text = normalize_title(title)
    for pattern, replacement in _ROLE_REPLACEMENTS:
        text = pattern.sub(replacement, text)
    return re.sub(r"[^\w\s]", " ", text)


_SENIORITY_SCORE: dict[Seniority, tuple[float, Status, str]] = {
    Seniority.INTERN: (100, "confirmed", "Internship / student position."),
    Seniority.JUNIOR: (100, "confirmed", "Junior / entry-level position."),
    Seniority.MID: (60, "partial", "Mid-level position; usually expects a few years of experience."),
    Seniority.SENIOR: (25, "mismatch", "Senior position."),
    Seniority.LEAD: (10, "mismatch", "Lead / principal position."),
}


def score_experience(
    job: JobFacts, req: JobRequirements, profile: ProfileSnapshot, semantic: SemanticResult | None
) -> tuple[list[Component], list[str]]:
    components: list[Component] = []
    concerns: list[str] = []

    if job.seniority in _SENIORITY_SCORE:
        score, status, detail = _SENIORITY_SCORE[job.seniority]
        components.append(Component("seniority", "Seniority", status, score, detail))
        if status == "mismatch":
            concerns.append(detail.replace(".", "") + " – likely above your current experience level.")
    else:
        components.append(Component("seniority", "Seniority", "missing", None, "Seniority is not stated."))

    have = round(profile.experience_years, 1)
    if req.min_years_experience is not None:
        need = req.min_years_experience
        if have >= need:
            components.append(
                Component(
                    "years", "Years of experience", "confirmed", 100, f"Asks for {need}+ years; you have ~{have}."
                )
            )
        else:
            score = max(0.0, 100 - 30 * (need - have))
            status: Status = "partial" if score >= 40 else "mismatch"
            components.append(
                Component("years", "Years of experience", status, score, f"Asks for {need}+ years; you have ~{have}.")
            )
            if status == "mismatch":
                concerns.append(f"Asks for {need}+ years of experience (you have ~{have}).")
    else:
        components.append(
            Component("years", "Years of experience", "missing", None, "No minimum years of experience stated.")
        )

    if profile.target_titles:
        job_role = role_text(job.title)
        best = max(fuzz.token_set_ratio(job_role, role_text(t)) for t in profile.target_titles)
        if best >= 80:
            components.append(Component("title", "Target role", "confirmed", 100, "The title matches a target role."))
        else:
            components.append(
                Component("title", "Target role", "partial", 50, "The title is not one of your target roles.")
            )

    if semantic is not None:
        sim = semantic.similarity
        label = "high" if sim >= 0.66 else "moderate" if sim >= 0.33 else "low"
        components.append(
            Component(
                "semantic",
                "Similarity to your experience",
                "confirmed" if sim >= 0.66 else "partial" if sim >= 0.33 else "mismatch",
                100 * sim,
                f"Semantic similarity between your experience and the job description is {label}.",
            )
        )
    return components, concerns


def _current_education(profile: ProfileSnapshot) -> tuple[EducationFact | None, EducationFact | None]:
    """(highest completed, highest in progress)."""
    completed = [e for e in profile.education if e.status == EducationStatus.COMPLETED and e.level]
    ongoing = [e for e in profile.education if e.status == EducationStatus.IN_PROGRESS and e.level]
    key = lambda e: DEGREE_RANK[e.level]  # noqa: E731
    return (max(completed, key=key) if completed else None, max(ongoing, key=key) if ongoing else None)


def score_education(job: JobFacts, req: JobRequirements, profile: ProfileSnapshot) -> tuple[list[Component], list[str]]:
    components: list[Component] = []
    concerns: list[str] = []
    completed, ongoing = _current_education(profile)

    if job.employment_type in (EmploymentType.WORKING_STUDENT, EmploymentType.INTERNSHIP):
        if ongoing and (ongoing.end_date is None or ongoing.end_date >= profile.today):
            components.append(
                Component("enrolment", "Student status", "confirmed", 100, "Student position and you are enrolled.")
            )
        else:
            components.append(
                Component("enrolment", "Student status", "mismatch", 10, "Student position, but you are not enrolled.")
            )
            concerns.append("This is a student position and usually requires enrolment.")

    edu = req.education
    if edu and edu.level and edu.level != DegreeLevel.OTHER:
        need = DEGREE_RANK[edu.level]
        expected = ongoing.end_date.strftime("%B %Y") if ongoing and ongoing.end_date else "a future date"
        if completed and DEGREE_RANK[completed.level] >= need:  # type: ignore[index]
            comp = Component("degree", "Degree", "confirmed", 100, f"Asks for a {edu.level} degree; you have one.")
        elif ongoing and DEGREE_RANK[ongoing.level] >= need:  # type: ignore[index]
            score = 80 if req.graduate_friendly else 70
            comp = Component(
                "degree",
                "Degree",
                "partial",
                score,
                f"Asks for a {edu.level} degree; yours is expected {expected}.",
            )
        elif edu.alternative_accepted:
            comp = Component(
                "degree", "Degree", "partial", 60, f"Asks for a {edu.level} degree or comparable experience."
            )
        elif not edu.required:
            comp = Component("degree", "Degree", "partial", 70, f"A {edu.level} degree is a plus.")
        else:
            comp = Component("degree", "Degree", "mismatch", 25, f"Asks for a {edu.level} degree.")
            concerns.append(f"Requires a {edu.level} degree.")
        components.append(comp)
    else:
        components.append(Component("degree", "Degree", "missing", None, "No degree requirement stated."))

    if req.graduate_friendly is True:
        signals = ", ".join(f"“{s}”" for s in req.graduate_signals[:3])
        components.append(
            Component(
                "graduate",
                "Graduate-friendly",
                "confirmed",
                100,
                f"Open to graduates / juniors{f' ({signals})' if signals else ''}.",
            )
        )
    elif req.graduate_friendly is False:
        components.append(
            Component("graduate", "Graduate-friendly", "mismatch", 30, "Aimed at experienced professionals.")
        )
    return components, concerns


def score_location_language(
    job: JobFacts, req: JobRequirements, profile: ProfileSnapshot
) -> tuple[list[Component], list[str], list[str]]:
    components: list[Component] = []
    concerns: list[str] = []
    hard: list[str] = []
    countries = profile.preferred_countries or {"DE"}

    if job.work_mode == WorkMode.REMOTE:
        if not profile.work_modes or "remote" in profile.work_modes:
            components.append(Component("location", "Location", "confirmed", 100, "Remote position."))
        else:
            components.append(
                Component("location", "Location", "partial", 70, "Remote position, but you did not select remote.")
            )
    elif job.country and job.country not in countries:
        components.append(
            Component("location", "Location", "mismatch", 0, f"Located in {job.country}, outside your countries.")
        )
        concerns.append(f"Located outside your preferred countries ({job.country}).")
        hard.append("country")
    elif job.city:
        mode = "" if job.work_mode == WorkMode.UNKNOWN else f" ({job.work_mode})"
        if job.city in profile.preferred_cities:
            components.append(
                Component("location", "Location", "confirmed", 100, f"{job.city}{mode} is a preferred location.")
            )
        elif job.work_mode == WorkMode.HYBRID:
            components.append(
                Component("location", "Location", "partial", 60, f"Hybrid in {job.city}, not a preferred location.")
            )
        elif profile.willing_to_relocate:
            components.append(
                Component("location", "Location", "partial", 70, f"{job.city}{mode}; you are open to relocating.")
            )
        else:
            components.append(
                Component("location", "Location", "partial", 40, f"{job.city}{mode} is not a preferred location.")
            )
    else:
        components.append(Component("location", "Location", "missing", None, "The location is not clear."))

    if job.work_mode == WorkMode.ONSITE and profile.work_modes and "onsite" not in profile.work_modes:
        concerns.append("On-site only, which is not one of your preferred work modes.")

    for lang in req.languages:
        have = profile.languages.get(lang.language)
        have_rank = LANGUAGE_RANK[have] if have else 0
        have_label = have.value.upper() if have and have.value not in ("fluent", "native") else (have or "none")
        need_level = lang.level or (LanguageLevel.B2 if lang.inferred else None)
        key = f"language_{lang.language.lower()}"
        label = f"{lang.language}"
        if not lang.required:
            ok = have_rank >= (LANGUAGE_RANK[need_level] if need_level else 3)
            components.append(
                Component(
                    key,
                    label,
                    "confirmed" if ok else "partial",
                    100 if ok else 75,
                    f"{lang.language} is a plus; your level: {have_label}.",
                )
            )
            continue
        if need_level is None:
            # Required, level not stated: B1+ is plausible, below is a real gap.
            score, status = (
                (100, "confirmed") if have_rank >= 4 else (60, "partial") if have_rank >= 3 else (25, "mismatch")
            )
            detail = f"{lang.language} required (level not stated); your level: {have_label}."
        else:
            gap = LANGUAGE_RANK[need_level] - have_rank
            score, status = (100, "confirmed") if gap <= 0 else (60, "partial") if gap == 1 else (15, "mismatch")
            source = "inferred from the German description" if lang.inferred else "required"
            detail = f"{lang.language} {need_level.value.upper()} {source}; your level: {have_label}."
        if lang.inferred and status == "mismatch":
            status = "partial"  # inferred, not stated: never a hard mismatch
            score = max(score, 35)
        components.append(Component(key, label, status, score, detail))  # type: ignore[arg-type]
        if status == "mismatch":
            concerns.append(f"Requires {lang.language} at a higher level than yours ({have_label}).")
            hard.append(key)
        elif lang.inferred and status == "partial":
            concerns.append(f"The description is in {lang.language}, so {lang.language} is probably needed.")
            if have_rank < LANGUAGE_RANK[LanguageLevel.B1]:
                hard.append(f"soft:{key}")
    if not req.languages:
        components.append(Component("language", "Language", "missing", None, "No language requirements found."))
    return components, concerns, hard


_PERIOD_FACTOR = {"year": Decimal(1), "month": Decimal(12), "hour": Decimal(40 * 52)}


def score_salary_employment(job: JobFacts, profile: ProfileSnapshot) -> tuple[list[Component], list[str]]:
    components: list[Component] = []
    concerns: list[str] = []
    if job.employment_type == EmploymentType.UNKNOWN:
        components.append(Component("employment", "Employment type", "missing", None, "Employment type not stated."))
    elif not profile.employment_types or job.employment_type.value in profile.employment_types:
        components.append(
            Component(
                "employment", "Employment type", "confirmed", 100, f"{job.employment_type} matches your preference."
            )
        )
    else:
        components.append(
            Component(
                "employment",
                "Employment type",
                "mismatch",
                20,
                f"{job.employment_type} is not one of your preferred employment types.",
            )
        )
        concerns.append(f"Employment type is {job.employment_type}.")

    offered = job.salary_max or job.salary_min
    factor = _PERIOD_FACTOR.get(job.salary_period or "year")
    if offered is None or factor is None:
        components.append(Component("salary", "Salary", "missing", None, "No salary information."))
    elif profile.salary_min is None:
        components.append(
            Component("salary", "Salary", "missing", None, "Salary is listed, but you have no salary expectation set.")
        )
    elif profile.salary_currency and job.salary_currency and profile.salary_currency != job.salary_currency:
        components.append(Component("salary", "Salary", "missing", None, "Salary is in a different currency."))
    else:
        yearly = offered * factor
        if yearly >= profile.salary_min:
            components.append(Component("salary", "Salary", "confirmed", 100, "Meets your salary expectation."))
        elif yearly >= profile.salary_min * Decimal("0.9"):
            components.append(Component("salary", "Salary", "partial", 70, "Slightly below your salary expectation."))
        else:
            components.append(Component("salary", "Salary", "mismatch", 25, "Below your salary expectation."))
            concerns.append("The listed salary is below your expectation.")
    return components, concerns


# --- Overall -----------------------------------------------------------------------------------------------------


def recommendation_for(score: int) -> Recommendation:
    for threshold, recommendation in THRESHOLDS:
        if score >= threshold:
            return recommendation
    return Recommendation.LOW


def score_match(
    job: JobFacts,
    req: JobRequirements,
    profile: ProfileSnapshot,
    *,
    weights: dict[str, float] | None = None,
    semantic: SemanticResult | None = None,
) -> MatchResult:
    weights = weights or DEFAULT_WEIGHTS
    tech, matching, missing, missing_optional, concerns = score_technical(req, profile, semantic)
    exp, exp_concerns = score_experience(job, req, profile, semantic)
    edu, edu_concerns = score_education(job, req, profile)
    loc, loc_concerns, hard = score_location_language(job, req, profile)
    sal, sal_concerns = score_salary_employment(job, profile)
    concerns += exp_concerns + edu_concerns + loc_concerns + sal_concerns

    categories = [
        CategoryResult("technical", weights["technical"], tech),
        CategoryResult("experience", weights["experience"], exp),
        CategoryResult("education", weights["education"], edu),
        CategoryResult("location_language", weights["location_language"], loc),
        CategoryResult("salary_employment", weights["salary_employment"], sal),
    ]
    known = [(c.score, c.weight) for c in categories if c.score is not None and c.weight > 0]
    total_weight = sum(c.weight for c in categories) or 1
    overall = sum(s * w for s, w in known) / sum(w for _, w in known) if known else 0.0  # type: ignore[operator]
    coverage_share = sum(w for _, w in known) / total_weight

    caps: list[str] = []
    if known and coverage_share < 1:
        pulled = overall - (overall - NEUTRAL_SCORE) * (1 - coverage_share) * UNCERTAINTY_PULL
        if round(pulled) != round(overall):
            caps.append(
                f"Adjusted towards neutral because the posting gives no information on "
                f"{round(100 * (1 - coverage_share))}% of the weighted criteria."
            )
        overall = pulled

    if any(c.key == "enrolment" and c.status == "mismatch" for c in edu):
        hard.append("enrolment")
    if any(c.key == "degree" and c.status == "mismatch" for c in edu):
        hard.append("degree")
    strict = [h for h in hard if not h.startswith("soft:")]
    if strict and overall > HARD_MISMATCH_CAP:
        overall = HARD_MISMATCH_CAP
        caps.append("Capped at “possible match” because a stated requirement is not met.")
    elif len(strict) < len(hard) and overall > SOFT_LANGUAGE_CAP:
        overall = SOFT_LANGUAGE_CAP
        caps.append("Capped at “good match” because the posting is in a language you speak below B1.")

    excluded_reason = _exclusion(job, req, profile)
    if excluded_reason:
        concerns.insert(0, excluded_reason)
        if overall > EXCLUSION_CAP:
            overall = EXCLUSION_CAP
            caps.append("Capped at “low priority” because of your exclusions.")

    missing_info = [c.detail for category in categories for c in category.components if c.status == "missing"]
    score = round(overall)
    recommendation = recommendation_for(score)
    if recommendation == Recommendation.STRONG and coverage_share < STRONG_MIN_COVERAGE:
        recommendation = Recommendation.GOOD
        caps.append("Shown as “good match” because too little information is available for “strong”.")
    return MatchResult(
        overall_score=score,
        coverage=round(coverage_share, 3),
        recommendation=recommendation,
        categories=categories,
        matching_skills=matching,
        missing_skills=missing,
        missing_optional_skills=missing_optional,
        concerns=list(dict.fromkeys(concerns)),
        missing_information=missing_info,
        relevant_experience=semantic.relevant_experience if semantic else [],
        caps=caps,
        semantic_similarity=semantic.similarity if semantic else None,
    )


def _exclusion(job: JobFacts, req: JobRequirements, profile: ProfileSnapshot) -> str | None:
    if job.company_normalized and job.company_normalized in profile.excluded_companies:
        return "You excluded this company."
    excluded_required = sorted(set(req.required_skills) & profile.excluded_technologies)
    if excluded_required:
        return f"Requires technologies you excluded: {', '.join(excluded_required)}."
    text = fold(f"{job.title} {job.description}")
    for keyword in profile.excluded_keywords:
        if keyword and keyword in text:
            return f"Mentions “{keyword}”, which you excluded."
    return None
