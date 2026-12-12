from app.matching.requirements import extract_requirements, split_sections
from app.models.enums import DegreeLevel, EmploymentType, LanguageLevel, Seniority

DESCRIPTION = """About us
We build software for exams.
Your tasks:
- Develop new features for our React frontend together with the team
- Maintain our Python services
Your profile:
- Degree in computer science or a comparable qualification
- At least 2 years of professional experience with TypeScript and React
- Fluent German and good English
Nice to have:
- Experience with Docker and Kubernetes
What we offer:
- Udemy budget for Java courses and German courses
"""


def extract(description=DESCRIPTION, *, title="Frontend Developer", language="en", seniority=Seniority.UNKNOWN):
    return extract_requirements(
        title=title,
        description=description,
        description_language=language,
        seniority=seniority,
        employment_type=EmploymentType.FULL_TIME,
    )


def test_sections_are_detected():
    sections = [section for section, _ in split_sections(DESCRIPTION)]
    assert sections[0] == "neutral"
    assert "responsibilities" in sections and "required" in sections and "optional" in sections
    assert sections[-1] == "benefits"


def test_required_and_optional_skills():
    req = extract()
    assert req.required_skills == ["TypeScript", "React"]
    # Python (only in tasks) and Docker/Kubernetes (nice to have) are optional; Java in benefits is ignored.
    assert req.optional_skills == ["Python", "Docker", "Kubernetes"]


def test_years_education_languages():
    req = extract()
    assert req.min_years_experience == 2
    assert req.education.level == DegreeLevel.BACHELOR
    assert req.education.alternative_accepted is True
    german = next(lang for lang in req.languages if lang.language == "German")
    assert german.level == LanguageLevel.C1 and german.required and not german.inferred
    english = next(lang for lang in req.languages if lang.language == "English")
    assert english.level == LanguageLevel.B2


def test_unknown_stays_unknown():
    req = extract("We are a friendly team.\nApply now!", title="Developer")
    assert req.required_skills == []
    assert req.min_years_experience is None
    assert req.education is None
    assert req.graduate_friendly is None


def test_german_description_implies_german():
    req = extract("Wir suchen Verstärkung für unser Team.", title="Entwickler", language="de")
    assert [(lang.language, lang.inferred) for lang in req.languages] == [("German", True)]


def test_german_years_and_graduate_signals():
    text = (
        "Dein Profil:\n- Erste Berufserfahrung oder Berufseinsteiger mit Studium der Informatik\n- 3-5 Jahre Erfahrung"
    )
    req = extract(text, title="Softwareentwickler", language="de")
    assert req.min_years_experience == 3
    assert req.graduate_friendly is False  # 3+ years beats the entry-level wording
    assert "berufseinsteiger" in req.graduate_signals


def test_junior_title_is_graduate_friendly():
    req = extract("Your profile:\n- React", title="Junior Frontend Developer", seniority=Seniority.JUNIOR)
    assert req.graduate_friendly is True
