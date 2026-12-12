from __future__ import annotations

from app.interview.builder import build_prep
from app.services import profile_service
from app.studio.builder import JobContext

CTX = JobContext(
    title="Full Stack Developer",
    company="Example Software GmbH",
    city="Berlin",
    required=["React", "TypeScript", "Kubernetes", "GraphQL"],
    optional=["Docker", "Rust"],
    responsibilities=["Build REST APIs with Flask for our booking product", "Review code of your colleagues"],
)


def build(app):
    with app.app_context():
        return build_prep(profile_service.get_profile(), CTX)


def test_questions_cover_profile_job_and_gaps(with_profile):
    prep = build(with_profile)
    keys = [q.key for q in prep.questions]
    assert keys[:2] == ["intro", "motivation"]
    assert {"exp:React", "exp:TypeScript", "task:0", "task:1", "tech:React", "tech:TypeScript", "tech:Docker"} <= set(
        keys
    )
    assert {"gap:Kubernetes", "gap:GraphQL"} <= set(keys)
    assert "exp:Kubernetes" not in keys and "tech:Kubernetes" not in keys
    assert keys[-3:] == ["beh:conflict", "beh:mistake", "beh:deadline"]
    assert len(keys) == len(set(keys))


def test_talking_points_come_from_the_profile(with_profile):
    prep = build(with_profile)
    by_key = {q.key: q for q in prep.questions}
    with with_profile.app_context():
        profile = profile_service.get_profile()
        highlights = {h for e in profile.experiences for h in e.highlights} | {
            h for p in profile.projects for h in p.highlights
        }
    evidence = by_key["exp:React"].talking_points[0]
    assert any(h in evidence for h in highlights)
    assert "JobPilot has no information about the company" in by_key["motivation"].talking_points[-1]
    assert all(q.sample_answer is None for q in prep.questions)


def test_gaps_are_honest_and_mark_related_skills(with_profile):
    prep = build(with_profile)
    gaps = {g.skill: g for g in prep.gaps}
    assert set(gaps) == {"Kubernetes", "GraphQL", "Rust"}
    assert gaps["GraphQL"].required and gaps["GraphQL"].related is None
    assert "does not show GraphQL" in gaps["GraphQL"].suggestion
    assert not gaps["Rust"].required
    assert gaps["Kubernetes"].related == "Docker"
