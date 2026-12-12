"""Observations derived from the dashboard statistics by fixed rules.

These are suggestions, not statistics: each one names the numbers it is based on (`basis`) so you can check it.
They never claim anything about the market beyond your own data.
"""

from __future__ import annotations

from collections import Counter
from typing import Any

from app.analytics.categories import LABELS as CATEGORY_LABELS
from app.matching.skills import coverage

MIN_JOBS = 3  # below this, patterns are noise
MIN_SUBMITTED_PER_CATEGORY = 3
GAP_SHARE = 0.25


def _join(items: list[str]) -> str:
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " and " + items[-1]


def _obs(key: str, text: str, basis: str, action: dict[str, Any] | None = None) -> dict[str, Any]:
    return {"id": key, "text": text, "basis": basis, "action": action}


def strongest_matches(good_matches: list[tuple[str, list[str]]], have: set[str]) -> dict[str, Any] | None:
    if len(good_matches) < MIN_JOBS:
        return None
    categories = Counter(c for c, _ in good_matches if c != "other")
    if not categories:
        return None
    category, n = categories.most_common(1)[0]
    skills = Counter(s for c, req in good_matches if c == category for s in req if coverage(s, have)[0] >= 1)
    top = [s for s, _ in skills.most_common(3)]
    text = f"Your strongest matches are {CATEGORY_LABELS[category]} positions"
    text += f" requiring {_join(top)}." if top else "."
    return _obs(
        "strongest_matches",
        text,
        f"{n} of {len(good_matches)} jobs rated good or strong are {CATEGORY_LABELS[category]} roles.",
        {"label": "Show best matches", "to": "/jobs", "search": {"sort": "score"}},
    )


def skill_gap(good_matches: list[tuple[str, list[str]]], have: set[str]) -> dict[str, Any] | None:
    if len(good_matches) < MIN_JOBS:
        return None
    counts = Counter(s for _, req in good_matches for s in set(req) if coverage(s, have)[0] == 0)
    if not counts:
        return None
    skill, n = counts.most_common(1)[0]
    if n < MIN_JOBS or n / len(good_matches) < GAP_SHARE:
        return None
    return _obs(
        f"skill_gap:{skill}",
        f"{n} of your {len(good_matches)} best-matching jobs require {skill}, which is not in your profile. "
        f"If you have used it, add it to your profile; otherwise it may be worth learning.",
        f"Required skills of {len(good_matches)} active jobs rated good or strong.",
        {"label": f"Jobs asking for {skill}", "to": "/jobs", "search": {"skill": skill, "sort": "score"}},
    )


def response_by_category(categories: list[dict[str, Any]]) -> dict[str, Any] | None:
    rows = [r for r in categories if r["submitted"] >= MIN_SUBMITTED_PER_CATEGORY]
    if len(rows) < 2:
        return None
    rated = sorted(rows, key=lambda r: r["responses"] / r["submitted"], reverse=True)
    best, worst = rated[0], rated[-1]
    if best["responses"] / best["submitted"] - worst["responses"] / worst["submitted"] < 0.2:
        return None
    return _obs(
        "response_by_category",
        f"Your response rate is higher for {best['label']} positions ({best['responses']} of {best['submitted']}) "
        f"than for {worst['label']} positions ({worst['responses']} of {worst['submitted']}).",
        "Submitted applications in the selected period; a response is any status after Applied, including rejections.",
    )


def observations(
    *,
    jobs: dict[str, int],
    applications: dict[str, Any],
    categories: list[dict[str, Any]],
    good_matches: list[tuple[str, list[str]]],
    overdue: int,
    have: set[str] | None,
) -> list[dict[str, Any]]:
    result: list[dict[str, Any] | None] = []
    if have is None:
        result.append(
            _obs(
                "no_profile",
                "Create your profile so jobs can be scored and documents generated.",
                "No candidate profile exists yet.",
                {"label": "Open profile", "to": "/profile"},
            )
        )
        have = set()
    if overdue:
        result.append(
            _obs(
                "reminders_due",
                f"{overdue} reminder{'s are' if overdue != 1 else ' is'} due.",
                "Open reminders whose due time has passed.",
                {"label": "Open applications", "to": "/applications"},
            )
        )
    if jobs["awaiting_review"]:
        n = jobs["awaiting_review"]
        result.append(
            _obs(
                "awaiting_review",
                f"{n} good or strong match{'es are' if n != 1 else ' is'} neither saved nor tracked yet.",
                "Active jobs rated good or strong without a saved mark or an application.",
                {"label": "Review matches", "to": "/jobs", "search": {"sort": "score", "recommendation": "strong"}},
            )
        )
    result.append(strongest_matches(good_matches, have))
    result.append(skill_gap(good_matches, have))
    result.append(response_by_category(categories))
    submitted = applications["submitted"]
    if submitted >= 10 and applications["responses"] == 0:
        result.append(
            _obs(
                "no_responses",
                f"None of your {submitted} submitted applications has had a response yet. Tailored CVs from the "
                "Studio and a follow-up after a week can help.",
                "Submitted applications in the selected period without a status after Applied.",
                {"label": "Open Studio", "to": "/studio"},
            )
        )
    if jobs["saved"] and applications["total"] == 0:
        result.append(
            _obs(
                "saved_not_tracked",
                f"You saved {jobs['saved']} job{'s' if jobs['saved'] != 1 else ''} but have no applications in this "
                "period. Track the ones you apply to so follow-ups are reminded.",
                "Saved jobs and applications in the selected period.",
                {"label": "Saved jobs", "to": "/saved"},
            )
        )
    return [o for o in result if o is not None]
