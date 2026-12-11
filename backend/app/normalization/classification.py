"""Rule-based classification of work mode, employment type, seniority and language.

These rules only use explicit signals from the listing. When nothing is explicit, the result is
'unknown': missing information must not be turned into a negative (or positive) fact.
"""

from __future__ import annotations

import re
from collections.abc import Iterable

from app.models.enums import EmploymentType, Seniority, WorkMode
from app.normalization.text import fold

_HYBRID = re.compile(r"\bhybrid\b|\bhybrides arbeiten\b|\bteilweise remote\b", re.I)
_REMOTE = re.compile(r"\b(fully remote|100\s?% remote|remote[- ]first|remote only|vollstandig remote)\b", re.I)
_ONSITE = re.compile(r"\b(on-?site only|onsite only|vor ort|in-office|office-based|präsenz)\b", re.I)


def classify_work_mode(
    *,
    remote_flag: bool | None,
    title: str,
    location: str | None,
    tags: Iterable[str],
    description: str | None,
) -> WorkMode:
    head = " ".join([title, location or "", *tags])
    if _HYBRID.search(head):
        return WorkMode.HYBRID
    if remote_flag is True or re.search(r"\bremote\b", head, re.I):
        return WorkMode.REMOTE
    if _ONSITE.search(head):
        return WorkMode.ONSITE
    body = description or ""
    if _HYBRID.search(body):
        return WorkMode.HYBRID
    if _REMOTE.search(body):
        return WorkMode.REMOTE
    return WorkMode.UNKNOWN


_EMPLOYMENT_RULES: list[tuple[EmploymentType, re.Pattern[str]]] = [
    (EmploymentType.WORKING_STUDENT, re.compile(r"werkstudent|working student|studentische", re.I)),
    (EmploymentType.INTERNSHIP, re.compile(r"\bintern(ship)?\b|praktik|pflichtpraktikum", re.I)),
    (EmploymentType.APPRENTICESHIP, re.compile(r"\bausbildung\b|apprentice|azubi|duales studium", re.I)),
    (EmploymentType.CONTRACT, re.compile(r"\bfreelanc|\bcontract(or)?\b|befristet|temporary", re.I)),
    (EmploymentType.PART_TIME, re.compile(r"part[- ]?time|teilzeit", re.I)),
    (EmploymentType.FULL_TIME, re.compile(r"full[- ]?time|vollzeit|permanent|festanstellung|unbefristet", re.I)),
]


def classify_employment_type(*, title: str, job_types: Iterable[str]) -> EmploymentType:
    # Title first (e.g. "Werkstudent Frontend"), then explicit job-type labels from the source.
    for text in (title, " ".join(job_types)):
        for employment_type, pattern in _EMPLOYMENT_RULES:
            if pattern.search(text):
                return employment_type
    return EmploymentType.UNKNOWN


_SENIORITY_RULES: list[tuple[Seniority, re.Pattern[str]]] = [
    (Seniority.INTERN, re.compile(r"\bintern(ship)?\b|praktik|werkstudent|working student", re.I)),
    (Seniority.LEAD, re.compile(r"\b(lead|principal|staff|head of|director|architect|teamleit)", re.I)),
    (Seniority.SENIOR, re.compile(r"\bsenior\b|\bsr\.?\b|\bexpert\b", re.I)),
    (
        Seniority.JUNIOR,
        re.compile(r"\bjunior\b|\bjr\.?\b|\bgraduate\b|\bentry[- ]level\b|\bberufseinst|absolvent|trainee", re.I),
    ),
    (Seniority.MID, re.compile(r"\bmid[- ]?(level|senior)?\b|\bprofessional\b|\bintermediate\b", re.I)),
]


def classify_seniority(*, title: str, job_types: Iterable[str]) -> Seniority:
    for text in (title, " ".join(job_types)):
        for seniority, pattern in _SENIORITY_RULES:
            if pattern.search(text):
                return seniority
    return Seniority.UNKNOWN


_DE_WORDS = {
    "und",
    "der",
    "die",
    "das",
    "mit",
    "fur",
    "wir",
    "sie",
    "ist",
    "eine",
    "ein",
    "auf",
    "von",
    "zu",
    "den",
    "bei",
    "uns",
    "deine",
    "dein",
    "ihre",
    "unser",
    "unsere",
    "als",
    "oder",
    "werden",
    "kenntnisse",
    "erfahrung",
    "aufgaben",
    "dich",
    "dir",
    "auch",
    "sowie",
}
_EN_WORDS = {
    "and",
    "the",
    "with",
    "for",
    "we",
    "you",
    "are",
    "our",
    "your",
    "is",
    "a",
    "an",
    "of",
    "to",
    "in",
    "on",
    "as",
    "or",
    "will",
    "experience",
    "skills",
    "team",
    "work",
    "be",
    "this",
    "that",
}


def detect_language(text: str | None) -> str | None:
    """Very small stop-word based detector for English vs German. Returns None when unsure."""
    if not text:
        return None
    words = re.findall(r"[a-zäöüß]+", fold(text[:5000]))
    if len(words) < 20:
        return None
    de = sum(1 for w in words if w in _DE_WORDS)
    en = sum(1 for w in words if w in _EN_WORDS)
    if de == en == 0:
        return None
    if de >= en * 1.5:
        return "de"
    if en >= de * 1.5:
        return "en"
    return None
