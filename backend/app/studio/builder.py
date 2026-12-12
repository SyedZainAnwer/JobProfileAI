"""Rule-based drafts: a tailored CV, a cover letter and application answers.

Every sentence is assembled from profile facts (and the job's title, company and extracted skill names). Nothing is
invented: facts the profile does not have become "[...]" placeholders the user must fill in, and job skills the
candidate does not have are listed as warnings, never added. Tailoring means selection and order only.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal

from app.matching.requirements import JobRequirements
from app.matching.skills import IMPLIES, canonical_skill, find_skills, skill_category
from app.models import CandidateProfile, EducationStatus, EmploymentType, Job, ProfileExperience, ProfileProject
from app.studio.content import (
    Answer,
    AnswersContent,
    CvContent,
    CvEntry,
    CvHeader,
    CvSection,
    LetterContent,
    SkillGroup,
)
from app.studio.templates import CATEGORY_LABELS, SECTION_HEADINGS, TEMPLATES, CvTemplate

Lang = str  # "en" | "de"

MONTHS_DE = [
    "Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August", "September", "Oktober", "November",
    "Dezember",
]  # fmt: skip
MONTHS_EN = [
    "January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November",
    "December",
]  # fmt: skip
LEVEL_LABELS = {
    "en": {"fluent": "fluent", "native": "native"},
    "de": {"fluent": "fließend", "native": "Muttersprache"},
}
EMPLOYMENT_LABELS = {
    "en": {
        EmploymentType.PART_TIME: "part-time",
        EmploymentType.INTERNSHIP: "internship",
        EmploymentType.WORKING_STUDENT: "working student",
        EmploymentType.CONTRACT: "contract",
        EmploymentType.APPRENTICESHIP: "apprenticeship",
    },
    "de": {
        EmploymentType.PART_TIME: "Teilzeit",
        EmploymentType.INTERNSHIP: "Praktikum",
        EmploymentType.WORKING_STUDENT: "Werkstudent",
        EmploymentType.CONTRACT: "Freiberuflich",
        EmploymentType.APPRENTICESHIP: "Ausbildung",
    },
}


@dataclass
class JobContext:
    title: str
    company: str
    city: str | None
    required: list[str]
    optional: list[str]
    responsibilities: list[str]

    @property
    def wanted(self) -> list[str]:
        return [*self.required, *(s for s in self.optional if s not in self.required)]


@dataclass
class Draft:
    content: CvContent | LetterContent | AnswersContent
    warnings: list[str] = field(default_factory=list)


def job_context(job: Job, requirements: JobRequirements) -> JobContext:
    return JobContext(
        title=job.title.strip(),
        company=job.company_name.strip(),
        city=job.city,
        required=list(requirements.required_skills),
        optional=list(requirements.optional_skills),
        responsibilities=list(requirements.responsibilities),
    )


# --- Profile facts -----------------------------------------------------------------------------------------------


def _canon(name: str) -> str:
    return canonical_skill(name) or name.strip()


def profile_skills(profile: CandidateProfile) -> dict[str, str]:
    """canonical name -> display name, for every skill the profile states (skills list + technologies)."""
    names: dict[str, str] = {}
    for skill in profile.skills:
        names.setdefault(_canon(skill.name), skill.name)
    for item in [*profile.experiences, *profile.projects]:
        for tech in item.technologies:
            names.setdefault(_canon(tech), tech)
    return names


def claimable_skills(profile: CandidateProfile) -> set[str]:
    """Skills a document may mention: stated ones, ones named in highlights, and what they imply (Next.js → React)."""
    have = set(profile_skills(profile))
    texts = [profile.summary or "", profile.headline or ""]
    for item in [*profile.experiences, *profile.projects]:
        texts += item.highlights
    for project in profile.projects:
        texts.append(project.description or "")
    for edu in profile.education:
        texts += edu.highlights
    have |= set(find_skills("\n".join(texts)))
    for skill in list(have):
        have |= set(IMPLIES.get(skill, ()))
    return have


def _item_skills(texts: list[str], technologies: list[str]) -> set[str]:
    skills = {_canon(t) for t in technologies} | set(find_skills("\n".join(texts)))
    for skill in list(skills):
        skills |= set(IMPLIES.get(skill, ()))
    return skills


def _relevance(skills: set[str], ctx: JobContext) -> int:
    return sum(2 if s in ctx.required else 1 for s in skills if s in ctx.required or s in ctx.optional)


def matched_skills(profile: CandidateProfile, ctx: JobContext) -> list[str]:
    """Job skills the candidate can claim, in the job's order (required first)."""
    have = claimable_skills(profile)
    return [s for s in ctx.wanted if s in have]


def missing_skills(profile: CandidateProfile, ctx: JobContext) -> list[str]:
    have = claimable_skills(profile)
    return [s for s in ctx.required if s not in have]


def _month(value: date | None) -> str:
    return value.strftime("%m/%Y") if value else ""


def _long_date(value: date, lang: Lang) -> str:
    if lang == "de":
        return f"{value.day}. {MONTHS_DE[value.month - 1]} {value.year}"
    return f"{value.day} {MONTHS_EN[value.month - 1]} {value.year}"


def _period(start: date | None, end: date | None, current: bool, lang: Lang) -> str:
    end_text = ("heute" if lang == "de" else "present") if current else _month(end)
    if start and end_text:
        return f"{_month(start)} – {end_text}"
    return _month(start) or end_text


def _join(items: list[str], lang: Lang) -> str:
    items = [i for i in items if i]
    if len(items) <= 1:
        return "".join(items)
    word = " und " if lang == "de" else " and "
    return ", ".join(items[:-1]) + word + items[-1]


def _language_label(language: str, level: str, lang: Lang) -> str:
    label = LEVEL_LABELS[lang].get(level, level.upper())
    return f"{language} ({label})"


def _sorted_experiences(profile: CandidateProfile) -> list[ProfileExperience]:
    def key(exp: ProfileExperience):
        return (not exp.is_current, -(exp.end_date or date.max).toordinal(), -(exp.start_date or date.min).toordinal())

    return sorted(profile.experiences, key=key)


def _current_experience(profile: CandidateProfile) -> ProfileExperience | None:
    return next((e for e in _sorted_experiences(profile) if e.is_current), None)


def _ranked_bullets(bullets: list[str], ctx: JobContext, limit: int) -> list[str]:
    scored = [(_relevance(_item_skills([b], []), ctx), -i, b) for i, b in enumerate(bullets)]
    chosen = sorted(scored, reverse=True)[:limit]
    return [b for _, _, b in chosen]


def _ranked_tags(technologies: list[str], ctx: JobContext) -> list[str]:
    wanted = ctx.wanted
    return sorted(technologies, key=lambda t: wanted.index(_canon(t)) if _canon(t) in wanted else len(wanted))


def _ranked_projects(profile: CandidateProfile, ctx: JobContext, limit: int) -> list[ProfileProject]:
    scored = []
    for i, project in enumerate(profile.projects):
        skills = _item_skills([project.description or "", *project.highlights], project.technologies)
        scored.append((_relevance(skills, ctx), -i, project))
    scored.sort(key=lambda row: (row[0], row[1]), reverse=True)
    chosen = [p for score, _, p in scored if score > 0][:limit]
    # Show at least two projects so a CV without overlapping projects still shows the candidate's work.
    for _, _, project in scored:
        if len(chosen) >= min(2, limit):
            break
        if project not in chosen:
            chosen.append(project)
    return chosen


def best_evidence(profile: CandidateProfile, skill: str) -> tuple[str, str] | None:
    """(where, highlight) for a skill: the most recent experience or a project that mentions it."""
    for exp in _sorted_experiences(profile):
        for bullet in exp.highlights:
            if skill in _item_skills([bullet], []):
                return exp.company, bullet
    for exp in _sorted_experiences(profile):
        if skill in _item_skills([], exp.technologies) and exp.highlights:
            return exp.company, exp.highlights[0]
    for project in profile.projects:
        if skill in _item_skills([project.description or "", *project.highlights], project.technologies):
            text = project.highlights[0] if project.highlights else (project.description or "")
            if text:
                return project.name, text
    return None


# --- CV ----------------------------------------------------------------------------------------------------------


def _skills_section(profile: CandidateProfile, ctx: JobContext, template: CvTemplate, lang: Lang) -> CvSection | None:
    names = profile_skills(profile)
    wanted = ctx.wanted
    order = {c: i for i, c in enumerate(template.category_order)}
    stated = {_canon(s.name): s for s in profile.skills}

    def category(canonical: str) -> str:
        own = stated.get(canonical)
        raw = (own.category if own and own.category else None) or skill_category(canonical) or "other"
        if raw in ("ml", "data", "ai"):
            raw = "other"
        return raw if raw in CATEGORY_LABELS["en"] else "other"

    # Stated skills always; technologies from roles/projects only when the job asks for them (no padding).
    chosen = [c for c in names if c in stated or c in wanted]
    chosen.sort(key=lambda c: (wanted.index(c) if c in wanted else len(wanted), list(names).index(c)))
    chosen = chosen[: template.max_skills]
    if not chosen:
        return None
    groups: dict[str, list[str]] = {}
    for canonical in chosen:
        groups.setdefault(category(canonical), []).append(names[canonical])
    ordered = sorted(groups.items(), key=lambda kv: order.get(kv[0], len(order)))
    return CvSection(
        kind="skills",
        heading=SECTION_HEADINGS[lang]["skills"],
        groups=[SkillGroup(label=CATEGORY_LABELS[lang][cat], items=items) for cat, items in ordered],
    )


def _experience_section(profile: CandidateProfile, ctx: JobContext, template: CvTemplate, lang: Lang) -> CvSection:
    entries = []
    for i, exp in enumerate(_sorted_experiences(profile)):
        meta = [_period(exp.start_date, exp.end_date, exp.is_current, lang), exp.location or ""]
        kind = EMPLOYMENT_LABELS[lang].get(exp.employment_type) if exp.employment_type else None
        if kind:
            meta.append(kind)
        limit = template.max_bullets if i < 2 else max(template.max_bullets - 2, 2)
        entries.append(
            CvEntry(
                title=exp.title,
                subtitle=exp.company,
                meta=" · ".join(m for m in meta if m) or None,
                bullets=_ranked_bullets(exp.highlights, ctx, limit),
                tags=_ranked_tags(exp.technologies, ctx),
            )
        )
    return CvSection(kind="experience", heading=SECTION_HEADINGS[lang]["experience"], entries=entries)


def _projects_section(profile: CandidateProfile, ctx: JobContext, template: CvTemplate, lang: Lang) -> CvSection:
    entries = []
    for project in _ranked_projects(profile, ctx, template.max_projects):
        bullets = ([project.description] if project.description else []) + _ranked_bullets(project.highlights, ctx, 3)
        entries.append(
            CvEntry(
                title=project.name,
                subtitle=project.role,
                meta=project.url,
                bullets=bullets,
                tags=_ranked_tags(project.technologies, ctx),
            )
        )
    return CvSection(kind="projects", heading=SECTION_HEADINGS[lang]["projects"], entries=entries)


def _education_section(profile: CandidateProfile, lang: Lang) -> CvSection:
    entries = []
    for edu in profile.education:
        period = _period(edu.start_date, edu.end_date, False, lang)
        if edu.status == EducationStatus.IN_PROGRESS and edu.end_date:
            expected = "voraussichtlich" if lang == "de" else "expected"
            period = f"{_month(edu.start_date)} – {_month(edu.end_date)} ({expected})".lstrip(" –")
        meta = " · ".join(m for m in [period, edu.location or ""] if m) or None
        bullets = list(edu.highlights)
        if edu.grade:
            bullets.insert(0, f"{'Note' if lang == 'de' else 'Grade'}: {edu.grade}")
        entries.append(CvEntry(title=edu.degree, subtitle=edu.institution, meta=meta, bullets=bullets))
    return CvSection(kind="education", heading=SECTION_HEADINGS[lang]["education"], entries=entries)


def contact_lines(profile: CandidateProfile) -> list[str]:
    links = [link.removeprefix("https://").removeprefix("http://").rstrip("/") for link in profile.links]
    return [x for x in [profile.location, profile.email, profile.phone, *links] if x]


def build_cv(profile: CandidateProfile, ctx: JobContext, *, template_key: str, lang: Lang) -> Draft:
    template = TEMPLATES[template_key]
    warnings: list[str] = []
    sections: dict[str, CvSection | None] = {}
    if profile.summary:
        sections["summary"] = CvSection(kind="summary", heading=SECTION_HEADINGS[lang]["summary"], text=profile.summary)
    else:
        warnings.append("Your profile has no summary, so the CV has no profile section.")
    sections["skills"] = _skills_section(profile, ctx, template, lang)
    if profile.experiences:
        sections["experience"] = _experience_section(profile, ctx, template, lang)
    if profile.projects:
        sections["projects"] = _projects_section(profile, ctx, template, lang)
    if profile.education:
        sections["education"] = _education_section(profile, lang)
    if profile.languages:
        sections["languages"] = CvSection(
            kind="languages",
            heading=SECTION_HEADINGS[lang]["languages"],
            text=", ".join(_language_label(x.language, str(x.level), lang) for x in profile.languages),
        )

    missing = missing_skills(profile, ctx)
    if missing:
        warnings.append(
            "Required by the job but not in your profile (not added to the CV): " + ", ".join(missing[:10]) + "."
        )
    if not profile.email:
        warnings.append("Your profile has no e-mail address; add one so the CV header is complete.")
    if lang == "de":
        warnings.append("Headings are German; your profile texts stay as written. Translate them before sending.")

    content = CvContent(
        header=CvHeader(
            name=profile.full_name or "[Your name]",
            headline=profile.headline,
            contact=contact_lines(profile),
        ),
        sections=[s for key in template.section_order if (s := sections.get(key)) is not None],
    )
    return Draft(content=content, warnings=warnings)


# --- Cover letter ------------------------------------------------------------------------------------------------


def _study_clause(profile: CandidateProfile, lang: Lang) -> str | None:
    edu = next((e for e in profile.education if e.status == EducationStatus.IN_PROGRESS), None)
    if edu is None:
        return None
    grad = f" ({'Abschluss voraussichtlich' if lang == 'de' else 'expected graduation'} {_month(edu.end_date)})"
    grad = grad if edu.end_date else ""
    if lang == "de":
        return f"Parallel studiere ich {edu.degree} an der {edu.institution}{grad}."
    return f"I am also studying for a {edu.degree} at {edu.institution}{grad}."


def _intro(profile: CandidateProfile, ctx: JobContext, lang: Lang) -> str:
    current = _current_experience(profile)
    latest = current or next(iter(_sorted_experiences(profile)), None)
    if lang == "de":
        text = f"hiermit bewerbe ich mich um die Stelle als {ctx.title} bei {ctx.company}."
        if latest:
            text += (
                f" Derzeit arbeite ich als {latest.title} bei {latest.company}."
                if current
                else f" Zuletzt habe ich als {latest.title} bei {latest.company} gearbeitet."
            )
    else:
        text = f"I am applying for the {ctx.title} position at {ctx.company}."
        if latest:
            text += (
                f" I currently work as {latest.title} at {latest.company}."
                if current
                else f" Most recently I worked as {latest.title} at {latest.company}."
            )
    study = _study_clause(profile, lang)
    return f"{text} {study}" if study else text


_IRREGULAR_PAST = {
    "built", "led", "wrote", "ran", "made", "took", "drove", "set", "grew", "won", "taught", "brought", "found",
    "kept", "held", "began", "chose", "spent", "sent", "met", "did", "rebuilt", "rewrote", "cut", "put",
}  # fmt: skip


def _evidence_sentence(where: str, highlight: str) -> str:
    """'At X I built ...' when the highlight starts with a past-tense verb, otherwise quote it after a colon."""
    sentence = highlight.strip().rstrip(".")
    first = sentence.split(" ", 1)[0].lower()
    if first.endswith("ed") or first in _IRREGULAR_PAST:
        return f"At {where} I {sentence[:1].lower() + sentence[1:]}."
    return f"At {where}: {sentence}."


def _skills_paragraph(profile: CandidateProfile, ctx: JobContext, lang: Lang) -> str | None:
    matched = matched_skills(profile, ctx)[:4]
    if not matched:
        return None
    if lang == "de":
        text = f"Die Stelle verlangt {_join(matched, lang)}; damit arbeite ich bereits."
        places: list[str] = []
        for skill in matched[:3]:
            evidence = best_evidence(profile, skill)
            if evidence and evidence[0] not in places:
                places.append(evidence[0])
        if places:
            text += f" Eingesetzt habe ich diese Technologien bei {_join(places, lang)}."
        return text
    text = f"The role asks for {_join(matched, lang)}, which I already use in my work."
    used: list[str] = []
    for skill in matched[:3]:
        evidence = best_evidence(profile, skill)
        if evidence and evidence[1] not in used:
            used.append(evidence[1])
            text += " " + _evidence_sentence(evidence[0], evidence[1])
        if len(used) == 2:
            break
    return text


def _project_paragraph(profile: CandidateProfile, ctx: JobContext, lang: Lang) -> str | None:
    projects = [p for p in _ranked_projects(profile, ctx, 1) if p.technologies or p.description]
    if not projects:
        return None
    project = projects[0]
    techs = _join(_ranked_tags(project.technologies, ctx)[:3], lang)
    if lang == "de":
        text = f"In meinem Projekt „{project.name}“"
        return text + (f" habe ich mit {techs} gearbeitet." if techs else " habe ich das praktisch angewendet.")
    description = (project.description or "").strip().rstrip(".")
    text = f"In my project {project.name}"
    if description and len(description) <= 80 and "." not in description:
        text += f" ({description[:1].lower() + description[1:]}),"
        description = ""
    text += f" I worked with {techs}" if techs else " I applied this in practice"
    return text + (f": {description}." if description else ".")


def _logistics(profile: CandidateProfile, lang: Lang) -> str | None:
    parts = []
    if profile.languages:
        labels = _join([_language_label(x.language, str(x.level), lang) for x in profile.languages], lang)
        parts.append(f"Ich spreche {labels}." if lang == "de" else f"I speak {labels}.")
    if profile.available_from:
        when = profile.available_from.strftime("%d.%m.%Y") if lang == "de" else _long_date(profile.available_from, lang)
        parts.append(f"Ich kann ab dem {when} beginnen." if lang == "de" else f"I can start on {when}.")
    if profile.work_authorization:
        parts.append(profile.work_authorization.strip().rstrip(".") + ".")
    return " ".join(parts) or None


def build_cover_letter(profile: CandidateProfile, ctx: JobContext, *, lang: Lang, today: date) -> Draft:
    warnings: list[str] = []
    why_company = (
        f"[Schreiben Sie ein bis zwei Sätze, warum Sie {ctx.company} interessiert, z. B. Produkt oder Mission.]"
        if lang == "de"
        else f"[Add one or two sentences on why {ctx.company} interests you, e.g. its product or mission.]"
    )
    paragraphs = [
        _intro(profile, ctx, lang),
        _skills_paragraph(profile, ctx, lang),
        _project_paragraph(profile, ctx, lang),
        why_company,
        _logistics(profile, lang),
        (
            "Über die Einladung zu einem Gespräch freue ich mich."
            if lang == "de"
            else "I would welcome the opportunity to discuss how I can contribute to your team."
        ),
    ]
    if not profile.available_from:
        warnings.append("No start date in your profile; the letter does not mention one.")
    if lang == "de":
        warnings.append("Quoted names and degrees stay as written in your profile.")
    missing = missing_skills(profile, ctx)
    if missing:
        warnings.append("Not claimed because your profile does not show them: " + ", ".join(missing[:10]) + ".")

    sender = [x for x in [profile.full_name, profile.location, profile.email, profile.phone] if x]
    recipient = [ctx.company] + ([ctx.city] if ctx.city else [])
    content = LetterContent(
        sender=sender,
        recipient=recipient,
        date=(f"{profile.location.split(',')[0]}, " if profile.location else "") + _long_date(today, lang),
        subject=f"Bewerbung als {ctx.title}" if lang == "de" else f"Application for the position of {ctx.title}",
        salutation="Sehr geehrte Damen und Herren," if lang == "de" else "Dear Hiring Team,",
        paragraphs=[p for p in paragraphs if p],
        closing="Mit freundlichen Grüßen" if lang == "de" else "Kind regards,",
        signature=profile.full_name or "[Your name]",
    )
    return Draft(content=content, warnings=warnings)


# --- Application answers -----------------------------------------------------------------------------------------

QUESTIONS = {
    "en": {
        "why_position": "Why are you interested in this position?",
        "why_company": "Why do you want to work for us?",
        "relevant_experience": "What relevant experience do you have?",
        "salary_expectation": "What are your salary expectations?",
        "start_date": "When can you start?",
    },
    "de": {
        "why_position": "Warum interessieren Sie sich für diese Stelle?",
        "why_company": "Warum möchten Sie bei uns arbeiten?",
        "relevant_experience": "Welche relevante Erfahrung bringen Sie mit?",
        "salary_expectation": "Was sind Ihre Gehaltsvorstellungen?",
        "start_date": "Wann können Sie anfangen?",
    },
}


def _money(value: Decimal, currency: str | None) -> str:
    return f"{int(value):,} {currency or 'EUR'}".replace(",", ".")


def build_answers(profile: CandidateProfile, ctx: JobContext, *, lang: Lang) -> Draft:
    warnings: list[str] = []
    q = QUESTIONS[lang]
    matched = matched_skills(profile, ctx)[:4]
    current = _current_experience(profile)

    if lang == "de":
        why_position = f"Die Stelle als {ctx.title} passt zu meiner Erfahrung"
        why_position += f" mit {_join(matched, lang)}." if matched else "."
        why_position += " [Ergänzen Sie, was Sie an der Aufgabe reizt.]"
    else:
        why_position = f"The {ctx.title} role fits my experience"
        why_position += f" with {_join(matched, lang)}." if matched else "."
        why_position += " [Add what attracts you to the tasks of this role.]"

    why_company = (
        f"[Was interessiert Sie an {ctx.company}? Nur eigene, überprüfbare Gründe angeben.]"
        if lang == "de"
        else f"[What interests you about {ctx.company}? Only use reasons you can verify.]"
    )

    lines = []
    for exp in _sorted_experiences(profile)[:3]:
        bullets = _ranked_bullets(exp.highlights, ctx, 1)
        period = _period(exp.start_date, exp.end_date, exp.is_current, lang)
        at = "bei" if lang == "de" else "at"
        line = f"{exp.title} {at} {exp.company} ({period})" if period else f"{exp.title} {at} {exp.company}"
        lines.append(f"{line}: {bullets[0]}" if bullets else line)
    relevant = "\n".join(lines) or ("[Beschreiben Sie Ihre relevante Erfahrung.]" if lang == "de" else "[Describe it.]")

    if profile.salary_min:
        amount = _money(profile.salary_min, profile.salary_currency)
        salary = (
            f"Meine Gehaltsvorstellung liegt bei {amount} brutto im Jahr, abhängig vom Gesamtpaket."
            if lang == "de"
            else f"My salary expectation is {amount} gross per year, depending on the overall package."
        )
    else:
        salary = "[Gehaltsvorstellung ergänzen]" if lang == "de" else "[Add your salary expectation]"
        warnings.append("No salary expectation in your profile.")

    if profile.available_from:
        start = (
            f"Ich kann ab dem {profile.available_from.strftime('%d.%m.%Y')} beginnen."
            if lang == "de"
            else f"I can start on {_long_date(profile.available_from, lang)}."
        )
    else:
        start = "[Frühestes Startdatum ergänzen]" if lang == "de" else "[Add your earliest start date]"
        if current:
            start += " " + ("[Kündigungsfrist prüfen]" if lang == "de" else "[Check your notice period]")

    answers = [
        Answer(key="why_position", question=q["why_position"], answer=why_position),
        Answer(key="why_company", question=q["why_company"], answer=why_company),
        Answer(key="relevant_experience", question=q["relevant_experience"], answer=relevant),
        Answer(key="salary_expectation", question=q["salary_expectation"], answer=salary),
        Answer(key="start_date", question=q["start_date"], answer=start),
    ]
    return Draft(content=AnswersContent(answers=answers), warnings=warnings)
