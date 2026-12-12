from datetime import date

import pytest

from app.models import EmploymentType, ProfileExperience
from app.schemas.profile import ProfileIn
from app.services import profile_service
from tests.conftest import profile_data


def test_replace_profile_round_trip(with_profile):
    profile = profile_service.get_profile()
    out = profile_service.to_schema(profile)
    assert out.headline == "Full-stack developer (React, TypeScript, Python)"
    assert [s.name for s in out.skills][:2] == ["TypeScript", "React"]
    assert out.experiences[0].is_current is True

    data = profile_data()
    data["skills"] = [{"name": "Go"}]
    data["experiences"] = []
    profile_service.replace_profile(ProfileIn.model_validate(data))
    out = profile_service.to_schema(profile_service.get_profile())
    assert [s.name for s in out.skills] == ["Go"]
    assert out.experiences == []


def test_signature_changes_with_content(with_profile):
    profile = profile_service.get_profile()
    before = profile_service.signature(profile)
    assert profile_service.signature(profile) == before
    data = profile_data()
    data["languages"][1]["level"] = "b2"
    profile_service.replace_profile(ProfileIn.model_validate(data))
    assert profile_service.signature(profile_service.get_profile()) != before


def test_experience_years_counts_overlaps_once_and_part_time_half():
    experiences = [
        ProfileExperience(
            company="A", title="Dev", start_date=date(2022, 1, 1), end_date=date(2022, 12, 31), employment_type=None
        ),
        ProfileExperience(  # overlaps 2022 completely: no extra time
            company="B", title="Dev", start_date=date(2022, 6, 1), end_date=date(2022, 9, 30), employment_type=None
        ),
        ProfileExperience(
            company="C",
            title="Student dev",
            start_date=date(2023, 1, 1),
            is_current=True,
            employment_type=EmploymentType.WORKING_STUDENT,
        ),
    ]
    assert profile_service.experience_years(experiences, date(2024, 12, 31)) == 2.0  # 12 months + 24 months * 0.5


def test_snapshot_uses_canonical_skills_and_cities(with_profile):
    snapshot = profile_service.snapshot(profile_service.get_profile(), date(2026, 12, 1))
    assert "Next.js" in snapshot.skills and "SQLAlchemy" in snapshot.skills  # from experience technologies
    assert snapshot.skills["Docker"] == "beginner"
    assert "München" in snapshot.preferred_cities
    assert snapshot.experience_years > 0


def test_chunks_describe_experience_and_projects(with_profile):
    chunks = profile_service.chunks(profile_service.get_profile())
    kinds = {c.kind for c in chunks}
    assert {"summary", "experience", "project", "skills"} <= kinds
    assert any("Flask and SQLAlchemy" in c.display for c in chunks)


def test_profile_validation():
    data = profile_data()
    data["skills"] = [{"name": "React"}, {"name": "react"}]
    with pytest.raises(ValueError, match="skills must be unique"):
        ProfileIn.model_validate(data)
    data = profile_data()
    data["experiences"][1]["end_date"] = "2020-01-01"
    with pytest.raises(ValueError, match="end_date"):
        ProfileIn.model_validate(data)


def test_import_without_user_fails(seeded, tmp_path):
    path = tmp_path / "profile.json"
    path.write_text('{"skills": []}', encoding="utf-8")
    with pytest.raises(profile_service.NoUserError):
        profile_service.import_file(path)
