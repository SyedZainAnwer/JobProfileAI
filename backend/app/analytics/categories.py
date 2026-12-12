"""Role category of a job title (for "applications by category" and insights). Rule-based, first match wins."""

from __future__ import annotations

import re

from app.normalization.text import fold

CATEGORIES: list[tuple[str, str, re.Pattern[str]]] = [
    ("fullstack", "Full-stack", re.compile(r"full[- ]?stack")),
    ("mobile", "Mobile", re.compile(r"\b(?:mobile|ios|android|flutter|react native)\b")),
    (
        "frontend",
        "Frontend",
        re.compile(r"front[- ]?end|\bui\b|\bux\b|\bweb ?(?:developer|entwickler)|\breact\b|angular|vue"),
    ),
    (
        "data",
        "Data & AI",
        re.compile(r"\bdata\b|machine learning|\bml\b|\bai\b|\bki\b|analytics|scientist|computer vision"),
    ),
    ("devops", "DevOps & cloud", re.compile(r"devops|\bsre\b|site reliability|cloud|platform|infrastructure")),
    ("qa", "QA & testing", re.compile(r"\bqa\b|quality assurance|\btest|tester")),
    ("backend", "Backend", re.compile(r"back[- ]?end|\bapi\b|python|java\b|golang|\bgo\b|node|\.net|php")),
    ("software", "Software engineering", re.compile(r"software|developer|entwickler|engineer|programm")),
]
LABELS = {key: label for key, label, _ in CATEGORIES} | {"other": "Other"}


def categorize(title: str | None) -> str:
    text = fold(title or "")
    for key, _, pattern in CATEGORIES:
        if pattern.search(text):
            return key
    return "other"
