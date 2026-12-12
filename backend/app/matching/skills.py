"""Skill taxonomy: canonical names, aliases (regex), categories and relations.

Extraction is dictionary-based on purpose: it is deterministic and explainable, and it can only find skills that
literally appear in a text. The local LLM may suggest more skills, but those are only accepted when they map to a
canonical skill that is grounded in the job text (see app/ai/analysis.py).
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from functools import lru_cache

from app.normalization.text import fold


@dataclass(frozen=True)
class SkillDef:
    name: str
    category: str
    patterns: tuple[str, ...]


def _s(name: str, category: str, *patterns: str) -> SkillDef:
    return SkillDef(name, category, patterns or (re.escape(name),))


# Regex alternatives, matched with word-ish boundaries. A leading '=' makes an alternative case-sensitive.
SKILLS: tuple[SkillDef, ...] = (
    # Languages
    _s("Python", "language", r"python"),
    _s("JavaScript", "language", r"javascript", r"ecmascript", r"=JS", r"=ES6"),
    _s("TypeScript", "language", r"typescript", r"=TS"),
    _s("Java", "language", r"java(?!\s*script)"),
    _s("Kotlin", "language", r"kotlin"),
    _s("C#", "language", r"c#", r"c sharp"),
    _s("C++", "language", r"c\+\+"),
    _s("Go", "language", r"golang", r"=Go(?=\s*(?:,|/|\)|and\b|und\b|or\b|oder\b|developer|engineer|backend))"),
    _s("Rust", "language", r"rust(?!\w)"),
    _s("PHP", "language", r"php"),
    _s("Ruby", "language", r"ruby(?!\s+on\s+rails)"),
    _s("Swift", "language", r"swift(?!\w)"),
    _s("Scala", "language", r"scala(?!\w)"),
    _s("SQL", "database", r"=SQL"),
    _s("HTML", "frontend", r"html5?"),
    _s("CSS", "frontend", r"css3?"),
    # Frontend
    _s("React", "frontend", r"react(?:\.?js)?(?!\s*native)"),
    _s("React Native", "frontend", r"react\s*native"),
    _s("Next.js", "frontend", r"next\.?js"),
    _s("Vue.js", "frontend", r"vue(?:\.?js)?(?:\s*3)?"),
    _s("Nuxt", "frontend", r"nuxt(?:\.?js)?"),
    _s("Angular", "frontend", r"angular(?:js)?"),
    _s("Svelte", "frontend", r"svelte(?:kit)?"),
    _s("Redux", "frontend", r"redux"),
    _s("Zustand", "frontend", r"zustand"),
    _s("TanStack Query", "frontend", r"tanstack\s*query", r"react[- ]query"),
    _s("TanStack Router", "frontend", r"tanstack\s*router"),
    _s("Tailwind CSS", "frontend", r"tailwind(?:\s*css)?"),
    _s("Bootstrap", "frontend", r"bootstrap"),
    _s("Sass", "frontend", r"sass", r"scss"),
    _s("Vite", "frontend", r"vite(?:js)?"),
    _s("Webpack", "frontend", r"webpack"),
    _s("Storybook", "frontend", r"storybook"),
    _s("Figma", "tools", r"figma"),
    _s("Accessibility", "frontend", r"accessibility", r"a11y", r"wcag", r"barrierefrei\w*"),
    # Backend
    _s("Node.js", "backend", r"node\.?js", r"nodejs"),
    _s("Express", "backend", r"express\.?js", r"=Express(?=\s*(?:,|/|\)|and|und|or|oder))"),
    _s("NestJS", "backend", r"nest\.?js"),
    _s("Flask", "backend", r"flask"),
    _s("Django", "backend", r"django"),
    _s("FastAPI", "backend", r"fast\s*api"),
    _s("Spring Boot", "backend", r"spring(?:\s*boot)?(?=\W)"),
    _s(".NET", "backend", r"\.net(?:\s*core)?", r"asp\.net"),
    _s("Ruby on Rails", "backend", r"ruby\s+on\s+rails", r"rails"),
    _s("Laravel", "backend", r"laravel"),
    _s("SQLAlchemy", "backend", r"sqlalchemy"),
    _s("REST APIs", "backend", r"rest(?:ful)?(?:[- ]?apis?|[- ]services?|[- ]schnittstellen)", r"=REST"),
    _s("GraphQL", "backend", r"graphql"),
    _s("gRPC", "backend", r"grpc"),
    _s("Microservices", "backend", r"micro-?services?"),
    _s("OpenAPI", "backend", r"openapi", r"swagger"),
    # Databases
    _s("PostgreSQL", "database", r"postgres(?:ql)?"),
    _s("MySQL", "database", r"mysql"),
    _s("MariaDB", "database", r"mariadb"),
    _s("MongoDB", "database", r"mongo(?:db)?"),
    _s("Redis", "database", r"redis"),
    _s("Elasticsearch", "database", r"elastic\s*search", r"opensearch"),
    _s("SQLite", "database", r"sqlite"),
    _s("Kafka", "backend", r"kafka"),
    _s("RabbitMQ", "backend", r"rabbitmq"),
    # DevOps / cloud
    _s("Docker", "devops", r"docker"),
    _s("Kubernetes", "devops", r"kubernetes", r"k8s"),
    _s("Terraform", "devops", r"terraform"),
    _s("AWS", "devops", r"=AWS", r"amazon web services"),
    _s("Azure", "devops", r"azure"),
    _s("Google Cloud", "devops", r"=GCP", r"google cloud"),
    _s("CI/CD", "devops", r"ci\s*/\s*cd", r"continuous (?:integration|delivery|deployment)"),
    _s("GitHub Actions", "devops", r"github\s*actions"),
    _s("GitLab CI", "devops", r"gitlab[- ]ci"),
    _s("Jenkins", "devops", r"jenkins"),
    _s("Linux", "devops", r"linux"),
    _s("Git", "tools", r"=Git(?!\s*(?:lab|hub))", r"git(?=\s*(?:,|/|\)))"),
    _s("GitLab", "tools", r"gitlab(?![- ]ci)"),
    _s("GitHub", "tools", r"github(?!\s*actions)"),
    _s("Jira", "tools", r"jira"),
    # Testing
    _s("Jest", "testing", r"jest"),
    _s("Vitest", "testing", r"vitest"),
    _s("Cypress", "testing", r"cypress"),
    _s("Playwright", "testing", r"playwright"),
    _s("Testing Library", "testing", r"testing[- ]library"),
    _s("pytest", "testing", r"pytest"),
    _s("Test automation", "testing", r"test[- ]?automation", r"automated test(?:s|ing)", r"testautomatisierung"),
    _s("Unit testing", "testing", r"unit[- ]?tests?(?:ing)?"),
    # Data / AI
    _s("Pandas", "data_ai", r"pandas"),
    _s("NumPy", "data_ai", r"numpy"),
    _s("PyTorch", "data_ai", r"pytorch"),
    _s("TensorFlow", "data_ai", r"tensorflow"),
    _s("scikit-learn", "data_ai", r"scikit[- ]learn", r"sklearn"),
    _s("OpenCV", "data_ai", r"opencv"),
    _s("LangChain", "data_ai", r"langchain"),
    _s("Ollama", "data_ai", r"ollama"),
    _s("LLMs", "data_ai", r"=LLMs?", r"large language models?", r"generative ai", r"gen ?ai"),
    _s("Machine Learning", "data_ai", r"machine learning", r"maschinelles lernen", r"=ML"),
    # Practices
    _s("Agile", "practice", r"agile?", r"scrum", r"kanban"),
    _s("Software architecture", "practice", r"software[- ]architektur", r"software architecture"),
    _s("Performance optimization", "practice", r"performance[- ]optimi[sz]ation", r"web performance"),
)

SKILL_BY_NAME: dict[str, SkillDef] = {fold(s.name): s for s in SKILLS}

# Having the key skill fully covers these skills.
IMPLIES: dict[str, tuple[str, ...]] = {
    "TypeScript": ("JavaScript",),
    "Next.js": ("React",),
    "PostgreSQL": ("SQL",),
    "MySQL": ("SQL",),
    "MariaDB": ("SQL", "MySQL"),
    "SQLite": ("SQL",),
    "Tailwind CSS": ("CSS",),
    "Sass": ("CSS",),
    "Bootstrap": ("CSS",),
    "GitLab": ("Git",),
    "GitHub": ("Git",),
    "GitLab CI": ("CI/CD",),
    "GitHub Actions": ("CI/CD",),
    "Jenkins": ("CI/CD",),
    "NestJS": ("Node.js",),
    "Express": ("Node.js",),
    "Nuxt": ("Vue.js",),
}

# Having the key skill partially covers these (transferable, half credit).
RELATED: dict[str, tuple[str, ...]] = {
    "JavaScript": ("TypeScript",),
    "React": ("Next.js", "React Native", "Vue.js", "Angular", "Svelte"),
    "Vue.js": ("React", "Angular", "Svelte"),
    "Angular": ("React", "Vue.js"),
    "PostgreSQL": ("MySQL", "MariaDB", "SQLite"),
    "MySQL": ("PostgreSQL", "MariaDB"),
    "Flask": ("Django", "FastAPI"),
    "Django": ("Flask", "FastAPI"),
    "FastAPI": ("Flask", "Django"),
    "Jest": ("Vitest",),
    "Vitest": ("Jest",),
    "Zustand": ("Redux",),
    "Redux": ("Zustand",),
    "TanStack Query": ("Redux",),
    "AWS": ("Azure", "Google Cloud"),
    "Azure": ("AWS", "Google Cloud"),
    "Google Cloud": ("AWS", "Azure"),
    "Docker": ("Kubernetes",),
    "Cypress": ("Playwright",),
    "Playwright": ("Cypress",),
    "Python": ("Pandas",),
}


@lru_cache(maxsize=1)
def _compiled() -> tuple[tuple[SkillDef, re.Pattern[str]], ...]:
    """One regex per skill. Patterns starting with '=' (acronyms like JS, ML, REST) are case-sensitive."""
    compiled = []
    for skill in SKILLS:
        loose = [p for p in skill.patterns if not p.startswith("=")]
        exact = [p[1:] for p in skill.patterns if p.startswith("=")]
        parts = []
        if loose:
            parts.append("(?i:" + "|".join(f"(?:{p})" for p in loose) + ")")
        parts += [f"(?:{p})" for p in exact]
        # Boundaries that also work for names containing '.', '+', '#' and '/'.
        pattern = rf"(?<![\w.#+])(?:{'|'.join(parts)})(?![\w#+]|\.\w)"
        compiled.append((skill, re.compile(pattern)))
    return tuple(compiled)


def find_skills(text: str | None) -> list[str]:
    """Canonical skill names mentioned in `text`, in order of first appearance."""
    if not text:
        return []
    found: list[tuple[int, str]] = []
    for skill, regex in _compiled():
        match = regex.search(text)
        if match:
            found.append((match.start(), skill.name))
    found.sort()
    return [name for _, name in found]


def canonical_skill(name: str) -> str | None:
    """Map free text (e.g. 'ReactJS', 'postgres') to a canonical skill name, or None if unknown."""
    name = name.strip()
    if not name:
        return None
    direct = SKILL_BY_NAME.get(fold(name))
    if direct:
        return direct.name
    hits = find_skills(name)
    return hits[0] if len(hits) == 1 else None


def skill_category(name: str) -> str | None:
    skill = SKILL_BY_NAME.get(fold(name))
    return skill.category if skill else None


def coverage(required: str, have: set[str]) -> tuple[float, str | None]:
    """How well the candidate's skills cover `required`: (credit 0..1, the skill that provides it)."""
    if required in have:
        return 1.0, required
    for skill in have:
        if required in IMPLIES.get(skill, ()):
            return 1.0, skill
    for skill in have:
        if required in RELATED.get(skill, ()):
            return 0.5, skill
    return 0.0, None
