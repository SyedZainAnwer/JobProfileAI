import io
import json
import zipfile
from datetime import date

import httpx
import pymupdf
import pytest

from app.ai.ollama import OllamaClient
from app.matching.requirements import JobRequirements
from app.models import LanguageLevel
from app.schemas.profile import ProfileIn
from app.services import profile_service
from app.studio import ai, builder, export
from app.studio.content import CONTENT_ADAPTER, AnswersContent, CvContent, LetterContent, iter_text, placeholders
from app.studio.factcheck import AllowedFacts, clean_paragraph
from app.studio.templates import suggest_template
from tests.conftest import profile_data

TODAY = date(2026, 12, 12)


@pytest.fixture
def profile(seeded):
    from app.services import auth_service

    auth_service.create_or_update_user("me@example.com", "a-long-test-password-123")
    data = profile_data() | {"email": "alex@example.com", "links": ["https://github.com/alex-example"]}
    return profile_service.replace_profile(ProfileIn.model_validate(data))


@pytest.fixture
def ctx():
    return builder.JobContext(
        title="Frontend Developer",
        company="Acme Example GmbH",
        city="München",
        required=["React", "TypeScript", "Kotlin"],
        optional=["Docker", "SQLAlchemy"],
        responsibilities=["Build user interfaces"],
    )


def all_text(content) -> str:
    return "\n".join(iter_text(content))


def test_template_suggestion():
    assert suggest_template("Senior Frontend Engineer (React)") == "frontend"
    assert suggest_template("Full-Stack Developer") == "fullstack"
    assert suggest_template("Fullstack Entwickler (m/w/d)") == "fullstack"
    assert suggest_template("Backend Engineer Python") == "software_engineer"


def test_cv_uses_only_profile_facts_and_prioritises_job_skills(profile, ctx):
    draft = builder.build_cv(profile, ctx, template_key="frontend", lang="en")
    cv = draft.content
    assert isinstance(cv, CvContent)
    text = all_text(cv)
    assert "Kotlin" not in text  # required by the job, not in the profile: never added
    assert any("Kotlin" in w for w in draft.warnings)
    assert cv.header.name == "Alex Example"
    assert cv.header.contact == ["Ingolstadt, Germany", "alex@example.com", "github.com/alex-example"]

    skills = next(s for s in cv.sections if s.kind == "skills")
    items = [i for g in skills.groups for i in g.items]
    assert items.index("React") < items.index("Python")
    assert "SQLAlchemy" in items  # a role technology the job asks for
    assert "MongoDB" not in items  # a project technology the job does not ask for: no padding

    experience = next(s for s in cv.sections if s.kind == "experience")
    assert [e.subtitle for e in experience.entries] == ["Example Software GmbH", "Sample Web Agency"]
    assert experience.entries[0].meta.startswith("05/2024 – present")
    assert experience.entries[0].tags[:2] == ["React", "TypeScript"]

    education = next(s for s in cv.sections if s.kind == "education")
    assert "(expected)" in education.entries[0].meta
    assert [s.kind for s in cv.sections][:2] == ["summary", "skills"]


def test_software_engineer_template_puts_experience_first(profile, ctx):
    cv = builder.build_cv(profile, ctx, template_key="software_engineer", lang="de").content
    assert [s.kind for s in cv.sections][:2] == ["summary", "experience"]
    assert cv.sections[1].heading == "Berufserfahrung"
    assert "heute" in cv.sections[1].entries[0].meta


def test_cover_letter_en_and_de(profile, ctx):
    letter = builder.build_cover_letter(profile, ctx, lang="en", today=TODAY).content
    assert isinstance(letter, LetterContent)
    text = all_text(letter)
    assert "Frontend Developer position at Acme Example GmbH" in text
    assert "I currently work as Software Engineer at Example Software GmbH" in text
    assert "Kotlin" not in text
    assert "English (fluent) and German (A2)" in text
    assert letter.date == "Ingolstadt, 12 December 2026"
    assert placeholders(letter) and "Acme Example GmbH" in placeholders(letter)[0]

    german = builder.build_cover_letter(profile, ctx, lang="de", today=TODAY).content
    assert german.salutation == "Sehr geehrte Damen und Herren,"
    assert german.subject == "Bewerbung als Frontend Developer"
    assert german.closing == "Mit freundlichen Grüßen"
    assert "Deutsch" not in all_text(german) or "fließend" not in all_text(german)


def test_answers_use_placeholders_for_unknown_facts(profile, ctx):
    draft = builder.build_answers(profile, ctx, lang="en")
    answers = {a.key: a.answer for a in draft.content.answers}
    assert answers["salary_expectation"] == "[Add your salary expectation]"
    assert answers["start_date"].startswith("[Add your earliest start date]")
    assert "with React, TypeScript, Docker and SQLAlchemy." in answers["why_position"]
    assert answers["relevant_experience"].startswith("Software Engineer at Example Software GmbH")

    data = profile_data() | {"salary_min": "55000", "available_from": "2027-04-01"}
    updated = profile_service.replace_profile(ProfileIn.model_validate(data))
    answers = {a.key: a.answer for a in builder.build_answers(updated, ctx, lang="de").content.answers}
    assert answers["salary_expectation"].startswith("Meine Gehaltsvorstellung liegt bei 55.000 EUR")
    assert answers["start_date"] == "Ich kann ab dem 01.04.2027 beginnen."


def test_fact_check_removes_unsupported_sentences():
    facts = AllowedFacts(
        skills={"React", "TypeScript"},
        numbers={"2024", "3"},
        languages={"English": LanguageLevel.FLUENT, "German": LanguageLevel.A2},
    )
    text = (
        "I build interfaces with React and TypeScript. I have 7 years of experience. I also know Kotlin well. "
        "I speak fluent German. See https://example.com for more. I improved load times by 40%. "
        "Since 2024 I have shipped features weekly."
    )
    cleaned = clean_paragraph(text, facts)
    assert cleaned == "I build interfaces with React and TypeScript. Since 2024 I have shipped features weekly."
    assert len(facts.removed) == 5
    assert any("Kotlin" in r for r in facts.removed)
    assert any("overstates your German level" in r for r in facts.removed)
    assert clean_paragraph("I have five years of professional experience.", facts) == ""


def fake_ollama(answer: dict) -> OllamaClient:
    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        assert "<job>" in body["messages"][1]["content"]
        assert "untrusted" in body["messages"][0]["content"]
        return httpx.Response(200, json={"message": {"content": json.dumps(answer)}})

    return OllamaClient("http://localhost:11434", "test-model", transport=httpx.MockTransport(handler))


def test_ai_refine_keeps_only_fact_checked_text(profile, ctx):
    draft = builder.build_cover_letter(profile, ctx, lang="en", today=TODAY)
    client = fake_ollama(
        {
            "paragraphs": [
                "At Example Software GmbH I built a React and TypeScript single-page application. "
                "I have 10 years of Kotlin experience.",
                "I led a team of 12 engineers.",
            ]
        }
    )
    refined = ai.refine(client, draft, profile, ctx, lang="en", today=TODAY)
    paragraphs = refined.content.paragraphs
    assert paragraphs[0] == "At Example Software GmbH I built a React and TypeScript single-page application."
    assert placeholders(refined.content)  # the company placeholder is kept
    assert paragraphs[-1] == draft.content.paragraphs[-1]
    assert "Kotlin" not in all_text(refined.content) and "12 engineers" not in all_text(refined.content)
    assert sum("Removed an AI sentence" in w for w in refined.warnings) == 2


def test_ai_refine_falls_back_when_nothing_survives(profile, ctx):
    draft = builder.build_cv(profile, ctx, template_key="frontend", lang="en")
    client = fake_ollama({"summary": "Kotlin expert with 15 years of experience."})
    refined = ai.refine(client, draft, profile, ctx, lang="en", today=TODAY)
    assert refined.content == draft.content
    assert any("rule-based draft is kept" in w for w in refined.warnings)


def test_content_schema_rejects_wrong_shapes():
    with pytest.raises(ValueError):
        CONTENT_ADAPTER.validate_python({"kind": "cv"})
    with pytest.raises(ValueError):
        CONTENT_ADAPTER.validate_python({"kind": "answers", "answers": []})
    ok = CONTENT_ADAPTER.validate_python({"kind": "answers", "answers": [{"key": "x", "question": "Q", "answer": "A"}]})
    assert isinstance(ok, AnswersContent)


def test_exports_render_text_safely(profile, ctx):
    letter = builder.build_cover_letter(profile, ctx, lang="de", today=TODAY).content
    letter.paragraphs.append("<script>alert(1)</script> Grüße – „Test“")
    pdf = export.to_pdf(letter)
    assert pdf.startswith(b"%PDF-")
    with pymupdf.open(stream=pdf, filetype="pdf") as doc:
        text = "\n".join(page.get_text() for page in doc)
    assert "<script>alert(1)</script> Grüße – „Test“" in text
    assert "Acme Example GmbH" in text
    assert "&lt;script&gt;" in export.to_html(letter)

    cv = builder.build_cv(profile, ctx, template_key="fullstack", lang="en").content
    docx = export.to_docx(cv)
    with zipfile.ZipFile(io.BytesIO(docx)) as archive:
        xml = archive.read("word/document.xml").decode()
    assert "Alex Example" in xml and "Example Software GmbH" in xml
    assert export.file_stem(doc_type="cover_letter", company="Acme Example GmbH", version=3) == (
        "cover-letter_Acme-Example-GmbH_v3"
    )


def test_job_context_from_requirements(seeded):
    from tests.conftest import make_job

    job = make_job()
    ctx = builder.job_context(job, JobRequirements(required_skills=["React"], optional_skills=["Docker", "React"]))
    assert ctx.wanted == ["React", "Docker"]
