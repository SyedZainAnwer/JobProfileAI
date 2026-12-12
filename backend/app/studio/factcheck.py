"""Fact check for LLM-written text: every sentence must be supported by the profile.

A sentence is removed (and reported) when it
- names a technology the candidate cannot claim,
- contains a number that is not in the profile or the job's title/company (years of experience, percentages, ...),
- claims a spoken language the profile lacks, or a level above the stated one,
- contains a URL or an e-mail address.
This is deliberately strict: a removed sentence costs a little fluency, an invented claim costs credibility.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from app.matching.skills import find_skills
from app.models import LANGUAGE_RANK, LanguageLevel

_SENTENCE = re.compile(r"(?<=[.!?])\s+(?=[A-ZÄÖÜ\"„(])")
_NUMBER = re.compile(r"(?<![\w/])\d+(?:[.,]\d+)?")
_URL_OR_MAIL = re.compile(r"https?://|www\.|\S+@\S+\.\w+", re.I)
_NUMBER_WORDS = {
    "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
    "zwei": 2, "drei": 3, "vier": 4, "fünf": 5, "sechs": 6, "sieben": 7, "acht": 8, "neun": 9, "zehn": 10,
}  # fmt: skip
_YEARS = re.compile(r"\b(" + "|".join(_NUMBER_WORDS) + r")\s+(?:\w+\s+)?(?:years?|jahre?n?)\b", re.I)
_LANGUAGES = {
    "German": re.compile(r"\b(?:german|deutsch(?:e|en|kenntnisse)?)\b", re.I),
    "English": re.compile(r"\b(?:english|englisch(?:e|en|kenntnisse)?)\b", re.I),
    "French": re.compile(r"\b(?:french|französisch)\b", re.I),
    "Spanish": re.compile(r"\b(?:spanish|spanisch)\b", re.I),
}
_HIGH_LEVEL = re.compile(
    r"\b(?:fluent|fluently|native|business[- ]fluent|proficient|c1|c2|fließend|verhandlungssicher|"
    r"muttersprach\w*|sehr gute?n?)\b",
    re.I,
)


@dataclass
class AllowedFacts:
    skills: set[str]
    numbers: set[str]
    languages: dict[str, LanguageLevel]
    removed: list[str] = field(default_factory=list)


def numbers_in(*texts: str) -> set[str]:
    found: set[str] = set()
    for text in texts:
        for value in _NUMBER.findall(text or ""):
            found.add(value.replace(",", "."))
            found.add(value.lstrip("0") or "0")
    return found


def sentence_issue(sentence: str, facts: AllowedFacts) -> str | None:
    if _URL_OR_MAIL.search(sentence):
        return "contains a link or e-mail address"
    unknown = [s for s in find_skills(sentence) if s not in facts.skills]
    if unknown:
        return "mentions " + ", ".join(unknown) + ", which your profile does not show"
    for value in _NUMBER.findall(sentence):
        normalized = value.replace(",", ".")
        if normalized not in facts.numbers and (value.lstrip("0") or "0") not in facts.numbers:
            return f"contains the number {value}, which is not in your profile"
    for word in _YEARS.findall(sentence):
        if str(_NUMBER_WORDS[word.lower()]) not in facts.numbers:
            return f"claims {word} years, which your profile does not show"
    for language, regex in _LANGUAGES.items():
        if not regex.search(sentence):
            continue
        level = facts.languages.get(language)
        if level is None:
            return f"mentions {language}, which is not in your profile"
        if _HIGH_LEVEL.search(sentence) and LANGUAGE_RANK[level] < LANGUAGE_RANK[LanguageLevel.C1]:
            return f"overstates your {language} level ({level.upper()})"
    return None


def clean_paragraph(text: str, facts: AllowedFacts) -> str:
    """Drop unsupported sentences; record why in facts.removed."""
    kept = []
    for sentence in _SENTENCE.split(text.strip()):
        sentence = sentence.strip()
        if not sentence:
            continue
        issue = sentence_issue(sentence, facts)
        if issue:
            preview = sentence if len(sentence) <= 120 else sentence[:117] + "..."
            facts.removed.append(f"Removed an AI sentence that {issue}: “{preview}”")
        else:
            kept.append(sentence)
    return " ".join(kept)
