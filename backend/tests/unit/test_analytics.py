from __future__ import annotations

import pytest

from app.analytics.categories import categorize
from app.analytics.insights import observations, response_by_category, skill_gap, strongest_matches


@pytest.mark.parametrize(
    ("title", "expected"),
    [
        ("Full Stack Developer (m/w/d)", "fullstack"),
        ("Frontend Engineer React", "frontend"),
        ("Werkstudent Backend Python", "backend"),
        ("Junior Software Engineer", "software"),
        ("Data Scientist", "data"),
        ("iOS Developer", "mobile"),
        ("DevOps Engineer", "devops"),
        ("QA Engineer", "qa"),
        ("Softwareentwickler Java", "backend"),
        ("Sales Manager", "other"),
    ],
)
def test_categorize(title, expected):
    assert categorize(title) == expected


GOOD = [("fullstack", ["React", "TypeScript", "Docker"])] * 3 + [("frontend", ["React", "Docker"])]
HAVE = {"React", "TypeScript", "Python"}


def test_strongest_matches_names_category_and_owned_skills():
    obs = strongest_matches(GOOD, HAVE)
    assert obs is not None
    assert obs["text"] == "Your strongest matches are Full-stack positions requiring React and TypeScript."
    assert "3 of 4" in obs["basis"]


def test_strongest_matches_needs_enough_jobs():
    assert strongest_matches(GOOD[:2], HAVE) is None


def test_skill_gap_is_worded_as_a_question_not_a_claim():
    obs = skill_gap(GOOD, HAVE)
    assert obs is not None and obs["id"] == "skill_gap:Docker"
    assert "4 of your 4" in obs["text"]
    assert "If you have used it, add it" in obs["text"]
    assert skill_gap(GOOD, HAVE | {"Docker"}) is None


def test_response_by_category_needs_a_real_difference():
    rows = [
        {"label": "Frontend", "submitted": 4, "responses": 3},
        {"label": "Backend", "submitted": 5, "responses": 1},
    ]
    obs = response_by_category(rows)
    assert obs is not None
    assert "higher for Frontend positions (3 of 4) than for Backend positions (1 of 5)" in obs["text"]
    rows[1]["responses"] = 3
    assert response_by_category(rows) is None
    assert response_by_category(rows[:1]) is None


def test_observations_without_profile_or_data():
    jobs = {"awaiting_review": 0, "saved": 0}
    apps = {"submitted": 0, "responses": 0, "total": 0}
    result = observations(jobs=jobs, applications=apps, categories=[], good_matches=[], overdue=0, have=None)
    assert [o["id"] for o in result] == ["no_profile"]


def test_observations_counts_and_plurals():
    jobs = {"awaiting_review": 1, "saved": 2}
    apps = {"submitted": 12, "responses": 0, "total": 0}
    result = observations(jobs=jobs, applications=apps, categories=[], good_matches=[], overdue=2, have=set())
    texts = {o["id"]: o["text"] for o in result}
    assert texts["reminders_due"] == "2 reminders are due."
    assert texts["awaiting_review"].startswith("1 good or strong match is")
    assert "None of your 12" in texts["no_responses"]
    assert texts["saved_not_tracked"].startswith("You saved 2 jobs")
    assert all(o["basis"] for o in result)
