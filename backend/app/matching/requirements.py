"""Rule-based extraction of job requirements.

Works on the plain-text description (one block element per line). Section headings decide whether a skill is
required ("Your profile", "Anforderungen") or optional ("Nice to have", "von Vorteil"); benefit sections are ignored.
Every value is either found in the text or left unknown (None / empty) — nothing is guessed.
"""

from __future__ import annotations

import re
from typing import Literal

from pydantic import BaseModel, Field

from app.matching.skills import find_skills
from app.models.enums import DegreeLevel, EmploymentType, LanguageLevel, Seniority

RULES_VERSION = "rules-1"

Section = Literal["required", "optional", "responsibilities", "benefits", "neutral"]


class LanguageRequirement(BaseModel):
    language: str = Field(max_length=30)  # English name: "German", "English"
    level: LanguageLevel | None = None
    required: bool = True
    inferred: bool = False  # True when derived from the description language, not stated


class EducationRequirement(BaseModel):
    level: DegreeLevel | None = None
    field: str | None = Field(default=None, max_length=200)
    required: bool = True
    alternative_accepted: bool = False  # "or comparable qualification / experience"


class JobRequirements(BaseModel):
    required_skills: list[str] = Field(default_factory=list, max_length=60)
    optional_skills: list[str] = Field(default_factory=list, max_length=60)
    min_years_experience: int | None = Field(default=None, ge=0, le=20)
    education: EducationRequirement | None = None
    languages: list[LanguageRequirement] = Field(default_factory=list, max_length=6)
    responsibilities: list[str] = Field(default_factory=list, max_length=10)
    graduate_friendly: bool | None = None
    graduate_signals: list[str] = Field(default_factory=list, max_length=10)


# --- Section detection -------------------------------------------------------------------------------------------

_HEADINGS: list[tuple[Section, re.Pattern[str]]] = [
    ("neutral", re.compile(r"about us|über uns|who we are|wer wir sind|the company|das unternehmen", re.I)),
    (
        "optional",
        re.compile(
            r"nice[- ]to[- ]have|bonus|plus ?points?|pluspunkte?|wünschenswert|von vorteil|what would be great|"
            r"would be a plus|preferred qualifications|optional|ideally you|idealerweise",
            re.I,
        ),
    ),
    (
        "benefits",
        re.compile(
            r"what we offer|we offer|our offer|benefits|perks|why (?:join|us|you'll love)|wir bieten|was wir bieten|"
            r"unser angebot|deine vorteile|ihre vorteile|das bieten wir|"
            r"apply|bewerb|contact|kontakt|diversity|equal opportunit",
            re.I,
        ),
    ),
    (
        "responsibilities",
        re.compile(
            r"responsibilit|your (?:tasks|role|mission|impact)|what you(?:'| wi)ll do|what you will be doing|"
            r"the role|in this role|your day|deine aufgaben|ihre aufgaben|aufgabengebiet|das erwartet dich|"
            r"was dich erwartet|deine rolle|tätigkeiten",
            re.I,
        ),
    ),
    (
        "required",
        re.compile(
            r"requirements|qualifications|your profile|about you|what you bring|you bring|you have|you(?:'| a)re|"
            r"must[- ]have|skills|what we(?:'re| are) looking for|who you are|what you need|dein profil|ihr profil|"
            r"anforderungen|qualifikation|das bringst du mit|was du mitbringst|was sie mitbringen|deine skills|"
            r"voraussetzungen|was wir erwarten|tech ?stack|technolog",
            re.I,
        ),
    ),
]

_OPTIONAL_INLINE = re.compile(
    r"\b(?:nice to have|a plus|is a plus|are a plus|would be a plus|bonus|ideally|preferred|advantageous|beneficial|"
    r"desirable|optional|wünschenswert|von vorteil|idealerweise|gerne|pluspunkt|wäre schön)\b",
    re.I,
)
_BULLET = re.compile(r"^\s*(?:[-•*·▪●–]|\d+[.)])\s*")


def _heading(line: str) -> Section | None:
    """A short line without sentence punctuation (or ending in ':') that names a section."""
    stripped = _BULLET.sub("", line).strip()
    if not stripped or len(stripped) > 70:
        return None
    looks_like_heading = stripped.endswith(":") or not re.search(r"[.;!?]\s*$", stripped)
    if not looks_like_heading or len(stripped.split()) > 9:
        return None
    for section, pattern in _HEADINGS:
        if pattern.search(stripped):
            return section
    return None


def split_sections(text: str) -> list[tuple[Section, str]]:
    """Label each non-empty line with the section it belongs to."""
    labelled: list[tuple[Section, str]] = []
    current: Section = "neutral"
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        heading = _heading(line)
        if heading is not None:
            current = heading
            continue
        labelled.append((current, line))
    return labelled


# --- Individual extractors ---------------------------------------------------------------------------------------

_NUMBER_WORDS = {
    "one": 1,
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
    "six": 6,
    "seven": 7,
    "eight": 8,
    "ten": 10,
    "ein": 1,
    "einem": 1,
    "zwei": 2,
    "drei": 3,
    "vier": 4,
    "fünf": 5,
    "sechs": 6,
}
_NUM = r"(\d{1,2}|" + "|".join(_NUMBER_WORDS) + r")"
_YEARS_EN = re.compile(
    rf"(?:at least|min(?:imum)?\.?|over|more than)?\s*{_NUM}\s*\+?\s*(?:(?:-|–|to)\s*\d{{1,2}}\s*\+?\s*)?"
    r"(?:years?|yrs?)(?:'|’)?\s+(?:of\s+)?(?:\w+\s+){0,3}?(?:experience|exp\b)",
    re.I,
)
_YEARS_DE = re.compile(
    rf"(?:mindestens|min\.?|über|mehr als)?\s*{_NUM}\s*\+?\s*(?:(?:-|–|bis)\s*\d{{1,2}}\s*)?"
    r"(?:jahre?n?|jährige[nr]?)\s+(?:\w+\s+){0,3}?(?:berufserfahrung|erfahrung|praxis)",
    re.I,
)
_SEVERAL_YEARS = re.compile(r"mehrjährige\w*\s+(?:\w+\s+)?(?:berufs)?erfahrung|several years of", re.I)


def _to_int(token: str) -> int | None:
    token = token.lower()
    if token.isdigit():
        return int(token)
    return _NUMBER_WORDS.get(token)


def extract_min_years(lines: list[tuple[Section, str]]) -> int | None:
    """Largest explicit 'N years of experience' outside optional/benefit sections (capped at 15)."""
    found: list[int] = []
    for section, line in lines:
        if section in ("optional", "benefits") or _OPTIONAL_INLINE.search(line):
            continue
        for regex in (_YEARS_EN, _YEARS_DE):
            for match in regex.finditer(line):
                value = _to_int(match.group(1))
                if value is not None and 0 < value <= 15:
                    found.append(value)
        if not found and _SEVERAL_YEARS.search(line):
            found.append(3)
    return max(found) if found else None


_EDU_PATTERNS: list[tuple[DegreeLevel, re.Pattern[str]]] = [
    (DegreeLevel.PHD, re.compile(r"\bph\.?d\b|doctorate|promotion\b|doktor", re.I)),
    (DegreeLevel.MASTER, re.compile(r"\bmaster(?:'?s)?\b|\bm\.?sc\b|diplom\b", re.I)),
    (
        DegreeLevel.BACHELOR,
        re.compile(
            r"\bbachelor(?:'?s)?\b|\bb\.?sc\b|(?:university|college) degree|\bdegree in\b|\bdegree\b|"
            r"hochschulabschluss|studium|studienabschluss|universitätsabschluss|abgeschlossene[sn]? (?:\w+ )?studium",
            re.I,
        ),
    ),
    (DegreeLevel.VOCATIONAL, re.compile(r"ausbildung|fachinformatiker|vocational training", re.I)),
]
_EDU_ALTERNATIVE = re.compile(
    r"or (?:a )?(?:comparable|equivalent|similar)|or equivalent (?:practical )?experience|"
    r"vergleichbare (?:qualifikation|ausbildung|erfahrung)|oder vergleichbar|bzw\. vergleichbar",
    re.I,
)
_EDU_FIELD = re.compile(
    r"computer science|informatik|wirtschaftsinformatik|software engineering|information technology|"
    r"mathemati\w+|engineering|naturwissenschaft\w*|data science|artificial intelligence|related field|"
    r"vergleichbare[rn]? (?:studiengang|fachrichtung)",
    re.I,
)
_STUDENT_CONTEXT = re.compile(r"studierende|student|enrolled|eingeschrieben|immatrikul", re.I)


def extract_education(lines: list[tuple[Section, str]]) -> EducationRequirement | None:
    for section, line in lines:
        if section == "benefits" or _STUDENT_CONTEXT.search(line):
            continue
        levels = [level for level, regex in _EDU_PATTERNS if regex.search(line)]
        if not levels:
            continue
        # "Bachelor or Master" -> the lowest level is enough.
        order = [DegreeLevel.VOCATIONAL, DegreeLevel.BACHELOR, DegreeLevel.MASTER, DegreeLevel.PHD]
        level = min(levels, key=order.index)
        field = _EDU_FIELD.search(line)
        return EducationRequirement(
            level=level,
            field=field.group(0) if field else None,
            required=section != "optional" and not _OPTIONAL_INLINE.search(line),
            alternative_accepted=bool(_EDU_ALTERNATIVE.search(line)) or level == DegreeLevel.VOCATIONAL,
        )
    return None


_LANG_NAMES = {
    "German": re.compile(r"\bgerman\b|\bdeutsch\w*", re.I),
    "English": re.compile(r"\benglish\b|\benglisch\w*", re.I),
}
_LEVELS: list[tuple[LanguageLevel, re.Pattern[str]]] = [
    (LanguageLevel.C2, re.compile(r"\bc2\b|native|mother tongue|muttersprach", re.I)),
    (
        LanguageLevel.C1,
        re.compile(
            r"\bc1\b|fluent|fluency|fließend|fliessend|verhandlungssicher|business[- ]level|business[- ]fluent|"
            r"excellent|proficient|proficiency|sehr gute|exzellente|ausgezeichnete|perfekt|full professional",
            re.I,
        ),
    ),
    (
        LanguageLevel.B2,
        re.compile(r"\bb2\b|good|solid|strong|gute|sichere|working knowledge|professional working", re.I),
    ),
    (LanguageLevel.B1, re.compile(r"\bb1\b|conversational|intermediate", re.I)),
    (LanguageLevel.A2, re.compile(r"\ba[12]\b|basic|grundkenntnisse|basis", re.I)),
]


def extract_languages(lines: list[tuple[Section, str]], description_language: str | None) -> list[LanguageRequirement]:
    result: dict[str, LanguageRequirement] = {}
    for section, line in lines:
        if section == "benefits":
            continue
        clauses = re.split(r"\band\b|\bund\b|\bsowie\b|[,;/]", line, flags=re.I)
        line_level = next((lvl for lvl, pattern in _LEVELS if pattern.search(line)), None)
        for language, regex in _LANG_NAMES.items():
            if not regex.search(line):
                continue
            # "German courses" / "Deutschkurs" in a perks line is not a requirement.
            if re.search(r"course|kurs|lessons|unterricht", line, re.I):
                continue
            clause = next((c for c in clauses if regex.search(c)), line)
            level = next((lvl for lvl, pattern in _LEVELS if pattern.search(clause)), None) or line_level
            required = section != "optional" and not _OPTIONAL_INLINE.search(clause)
            existing = result.get(language)
            if existing is None or (required and not existing.required) or (level and not existing.level):
                result[language] = LanguageRequirement(language=language, level=level, required=required)
    if description_language == "de" and "German" not in result:
        result["German"] = LanguageRequirement(language="German", level=None, required=True, inferred=True)
    if description_language == "en" and "English" not in result:
        result["English"] = LanguageRequirement(language="English", level=None, required=True, inferred=True)
    return list(result.values())


_GRADUATE = re.compile(
    r"graduates?\b|new grad|entry[- ]level|career (?:starter|entry)|berufseinsteiger\w*|berufsanfänger\w*|"
    r"absolvent\w*|hochschulabsolvent\w*|first (?:professional|work|industry) experience|erste (?:berufs)?erfahrung|"
    r"no (?:prior )?experience (?:required|needed)|junior|trainee|einstieg|young professional",
    re.I,
)


def graduate_signals(title: str, lines: list[tuple[Section, str]]) -> list[str]:
    signals: list[str] = []
    for text in [title, *[line for section, line in lines if section != "benefits"]]:
        for match in _GRADUATE.finditer(text):
            phrase = match.group(0).lower()
            if phrase not in signals:
                signals.append(phrase)
    return signals[:10]


def extract_responsibilities(lines: list[tuple[Section, str]]) -> list[str]:
    items = [_BULLET.sub("", line).strip() for section, line in lines if section == "responsibilities"]
    return [item[:200] for item in items if len(item) >= 15][:8]


def extract_skills(title: str, lines: list[tuple[Section, str]]) -> tuple[list[str], list[str]]:
    """(required, optional). Without an explicit requirements section, every mentioned skill counts as required."""
    has_required_section = any(section == "required" for section, _ in lines)
    required: list[str] = list(find_skills(title))
    optional: list[str] = []
    for section, line in lines:
        if section == "benefits":
            continue
        skills = find_skills(line)
        if not skills:
            continue
        is_optional = section == "optional" or bool(_OPTIONAL_INLINE.search(line))
        if not is_optional and section in ("neutral", "responsibilities") and has_required_section:
            is_optional = True  # tech mentioned in intro/tasks only: relevant, but not a stated requirement
        target = optional if is_optional else required
        for skill in skills:
            if skill not in target:
                target.append(skill)
    optional = [skill for skill in optional if skill not in required]
    return required[:60], optional[:60]


def extract_requirements(
    *,
    title: str,
    description: str | None,
    description_language: str | None,
    seniority: Seniority,
    employment_type: EmploymentType,
) -> JobRequirements:
    lines = split_sections(description or "")
    required, optional = extract_skills(title, lines)
    min_years = extract_min_years(lines)
    signals = graduate_signals(title, lines)

    graduate_friendly: bool | None = None
    if (
        signals
        or seniority in (Seniority.INTERN, Seniority.JUNIOR)
        or employment_type
        in (
            EmploymentType.INTERNSHIP,
            EmploymentType.WORKING_STUDENT,
        )
    ):
        graduate_friendly = True
    if seniority in (Seniority.SENIOR, Seniority.LEAD) or (min_years is not None and min_years >= 3):
        graduate_friendly = False

    return JobRequirements(
        required_skills=required,
        optional_skills=optional,
        min_years_experience=min_years,
        education=extract_education(lines),
        languages=extract_languages(lines, description_language),
        responsibilities=extract_responsibilities(lines),
        graduate_friendly=graduate_friendly,
        graduate_signals=signals,
    )
