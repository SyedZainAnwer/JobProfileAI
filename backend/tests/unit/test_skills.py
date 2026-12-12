from app.matching.skills import canonical_skill, coverage, find_skills


def test_finds_canonical_skills_with_aliases():
    text = "Frontend Developer (React/TypeScript). You know JS, Node.js, REST APIs and Postgres. Vue.js, C++ and C#."
    assert find_skills(text) == [
        "React",
        "TypeScript",
        "JavaScript",
        "Node.js",
        "REST APIs",
        "PostgreSQL",
        "Vue.js",
        "C++",
        "C#",
    ]


def test_acronyms_are_case_sensitive_and_words_are_not_matched_inside_others():
    assert find_skills("rest of the team, going, trusts, scripts, ts-node, mlops") == []
    assert find_skills("Machine learning (ML) with Python") == ["Machine Learning", "Python"]


def test_java_is_not_javascript():
    assert find_skills("JavaScript only") == ["JavaScript"]
    assert find_skills("Java and Kotlin") == ["Java", "Kotlin"]


def test_canonical_skill():
    assert canonical_skill("ReactJS") == "React"
    assert canonical_skill("postgres") == "PostgreSQL"
    assert canonical_skill("Tailwind") == "Tailwind CSS"
    assert canonical_skill("Moodle") is None


def test_coverage_implied_and_related():
    assert coverage("SQL", {"PostgreSQL"}) == (1.0, "PostgreSQL")
    assert coverage("JavaScript", {"TypeScript"}) == (1.0, "TypeScript")
    assert coverage("Next.js", {"React"}) == (0.5, "React")
    assert coverage("Kubernetes", {"React"}) == (0.0, None)
