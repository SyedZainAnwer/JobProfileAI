from datetime import date
from decimal import Decimal

from app.matching.requirements import EducationRequirement, JobRequirements, LanguageRequirement
from app.matching.scoring import (
    DEFAULT_WEIGHTS,
    EducationFact,
    JobFacts,
    ProfileSnapshot,
    SemanticResult,
    role_text,
    score_match,
)
from app.models.enums import (
    DegreeLevel,
    EducationStatus,
    EmploymentType,
    LanguageLevel,
    Recommendation,
    Seniority,
    WorkMode,
)


def profile(**overrides) -> ProfileSnapshot:
    base = {
        "skills": {"React": None, "TypeScript": "advanced", "Python": None, "PostgreSQL": None, "Docker": "beginner"},
        "preferred_technologies": set(),
        "excluded_technologies": set(),
        "excluded_companies": set(),
        "excluded_keywords": [],
        "target_titles": ["Frontend Developer", "Full-Stack Developer"],
        "preferred_cities": {"München", "Ingolstadt"},
        "preferred_countries": {"DE"},
        "work_modes": {"remote", "hybrid", "onsite"},
        "willing_to_relocate": None,
        "employment_types": {"full_time"},
        "salary_min": None,
        "salary_currency": "EUR",
        "languages": {"English": LanguageLevel.FLUENT, "German": LanguageLevel.A2},
        "education": [
            EducationFact(DegreeLevel.BACHELOR, EducationStatus.IN_PROGRESS, date(2027, 3, 1), "Computer Science")
        ],
        "experience_years": 2.5,
        "today": date(2026, 12, 12),
    }
    return ProfileSnapshot(**{**base, **overrides})


def job(**overrides) -> JobFacts:
    base = {
        "title": "Frontend Developer",
        "company_normalized": "acme",
        "description": "",
        "city": "München",
        "country": "DE",
        "work_mode": WorkMode.HYBRID,
        "employment_type": EmploymentType.FULL_TIME,
        "seniority": Seniority.JUNIOR,
        "salary_min": None,
        "salary_max": None,
        "salary_currency": None,
        "salary_period": None,
    }
    return JobFacts(**{**base, **overrides})


def reqs(**overrides) -> JobRequirements:
    base = {
        "required_skills": ["React", "TypeScript"],
        "optional_skills": ["Docker"],
        "languages": [LanguageRequirement(language="English", level=LanguageLevel.B2)],
        "graduate_friendly": True,
    }
    return JobRequirements(**{**base, **overrides})


def category(result, key):
    return next(c for c in result.categories if c.key == key)


def test_strong_match_is_reproducible():
    first = score_match(job(), reqs(), profile())
    second = score_match(job(), reqs(), profile())
    assert first.breakdown() == second.breakdown()
    assert first.recommendation == Recommendation.STRONG
    assert [m["skill"] for m in first.matching_skills] == ["React", "TypeScript", "Docker"]
    assert first.missing_skills == []


def test_missing_skills_and_partial_credit():
    result = score_match(job(), reqs(required_skills=["React", "Next.js", "Go"]), profile())
    assert result.missing_skills == ["Go"]
    nextjs = next(m for m in result.matching_skills if m["skill"] == "Next.js")
    assert nextjs["via"] == "React" and nextjs["credit"] == 0.5
    technical = category(result, "technical")
    assert technical.components[0].score == 50  # (1 + 0.5 + 0) / 3
    assert technical.status == "partial"


def test_beginner_skill_counts_less():
    result = score_match(job(), reqs(required_skills=["Docker"], optional_skills=[]), profile())
    assert category(result, "technical").components[0].score == 60


def test_missing_information_is_not_a_mismatch():
    bare = score_match(
        job(seniority=Seniority.UNKNOWN, employment_type=EmploymentType.UNKNOWN, city=None, work_mode=WorkMode.UNKNOWN),
        JobRequirements(),
        profile(),
    )
    assert category(bare, "technical").status == "missing"
    assert category(bare, "salary_employment").status == "missing"
    assert all(c.status != "mismatch" for c in bare.categories)
    assert bare.coverage < 0.5
    assert bare.missing_information  # listed for the user


def test_little_information_is_pulled_towards_neutral_and_not_strong():
    result = score_match(
        job(employment_type=EmploymentType.UNKNOWN),
        reqs(required_skills=[], optional_skills=[], languages=[]),
        profile(),
    )
    assert result.coverage < 0.6
    assert result.recommendation != Recommendation.STRONG
    assert any("neutral" in cap for cap in result.caps)


def test_senior_role_and_years_gap_are_concerns():
    result = score_match(
        job(seniority=Seniority.SENIOR), reqs(min_years_experience=5, graduate_friendly=False), profile()
    )
    assert category(result, "experience").status == "mismatch"
    assert any("5+ years" in concern for concern in result.concerns)
    assert result.recommendation in (Recommendation.POSSIBLE, Recommendation.LOW, Recommendation.GOOD)


def test_required_german_c1_caps_at_possible():
    req = reqs(languages=[LanguageRequirement(language="German", level=LanguageLevel.C1)])
    result = score_match(job(), req, profile())
    assert result.overall_score <= 59
    assert any("possible" in cap for cap in result.caps)
    assert any("German" in concern for concern in result.concerns)


def test_inferred_german_is_partial_and_soft_capped():
    req = reqs(languages=[LanguageRequirement(language="German", required=True, inferred=True)])
    result = score_match(job(), req, profile())
    german = next(c for c in category(result, "location_language").components if c.key == "language_german")
    assert german.status == "partial"
    assert result.overall_score <= 74


def test_master_degree_required_is_mismatch_but_bachelor_in_progress_is_partial():
    master = score_match(job(), reqs(education=EducationRequirement(level=DegreeLevel.MASTER)), profile())
    assert next(c for c in category(master, "education").components if c.key == "degree").status == "mismatch"
    bachelor = score_match(job(), reqs(education=EducationRequirement(level=DegreeLevel.BACHELOR)), profile())
    degree = next(c for c in category(bachelor, "education").components if c.key == "degree")
    assert degree.status == "partial" and "March 2027" in degree.detail


def test_working_student_needs_enrolment():
    enrolled = score_match(job(employment_type=EmploymentType.WORKING_STUDENT), reqs(), profile())
    assert next(c for c in category(enrolled, "education").components if c.key == "enrolment").status == "confirmed"
    graduated = profile(education=[EducationFact(DegreeLevel.BACHELOR, EducationStatus.COMPLETED, None, None)])
    result = score_match(job(employment_type=EmploymentType.WORKING_STUDENT), reqs(), graduated)
    assert result.overall_score <= 59


def test_location_rules():
    remote = score_match(job(work_mode=WorkMode.REMOTE, city=None), reqs(), profile())
    assert category(remote, "location_language").components[0].status == "confirmed"
    abroad = score_match(job(country="US", city="New York", work_mode=WorkMode.ONSITE), reqs(), profile())
    assert abroad.overall_score <= 59
    elsewhere = score_match(job(city="Hamburg", work_mode=WorkMode.ONSITE), reqs(), profile(willing_to_relocate=True))
    assert category(elsewhere, "location_language").components[0].score == 70


def test_salary_below_expectation():
    result = score_match(
        job(salary_min=Decimal(3000), salary_max=Decimal(3500), salary_currency="EUR", salary_period="month"),
        reqs(),
        profile(salary_min=Decimal(55000)),
    )
    salary = next(c for c in category(result, "salary_employment").components if c.key == "salary")
    assert salary.status == "mismatch"  # 42,000 a year


def test_exclusions_cap_at_low_priority():
    result = score_match(job(), reqs(), profile(excluded_technologies={"TypeScript"}))
    assert result.overall_score <= 39
    assert result.recommendation == Recommendation.LOW
    assert result.concerns[0].startswith("Requires technologies you excluded")


def test_weights_change_the_score():
    req = reqs(min_years_experience=6)
    default = score_match(job(seniority=Seniority.MID), req, profile())
    tech_heavy = score_match(
        job(seniority=Seniority.MID),
        req,
        profile(),
        weights={**DEFAULT_WEIGHTS, "technical": 60, "experience": 0},
    )
    assert tech_heavy.overall_score > default.overall_score


def test_semantic_similarity_feeds_experience_and_relevant_items():
    semantic = SemanticResult(similarity=0.9, raw=0.6, relevant_experience=["Engineer at Example: built a React app"])
    result = score_match(job(), reqs(), profile(), semantic=semantic)
    assert any(c.key == "semantic" for c in category(result, "experience").components)
    assert result.relevant_experience == ["Engineer at Example: built a React app"]


def test_role_text_normalises_german_and_english_titles():
    assert role_text("Fullstack-Entwickler (m/w/d)") == role_text("Full-Stack Developer")
    assert role_text("Software Engineer, Frontend (all genders)") == "software developer frontend"
