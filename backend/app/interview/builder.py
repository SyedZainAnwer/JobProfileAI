"""Rule-based interview preparation from the job's requirements and your profile.

Questions are the ones an interviewer is likely to ask given the job's skills and tasks; talking points come only
from your profile (experience and project highlights). Skills you lack become honest "gap" questions, never claims.
"""

from __future__ import annotations

from app.interview.content import PrepContent, PrepGap, PrepQuestion
from app.matching.skills import coverage, find_skills
from app.models import CandidateProfile, EducationStatus
from app.studio import builder
from app.studio.builder import JobContext

MAX_EXPERIENCE = 4
MAX_TECHNICAL = 4
MAX_TASKS = 3
MAX_GAPS = 3

TECHNICAL: dict[str, str] = {
    "React": "How does React decide when to re-render a component, and how would you avoid unnecessary renders?",
    "TypeScript": "What do you gain from TypeScript over JavaScript, and when would you use a union type or generics?",
    "JavaScript": "Explain the event loop: what happens when a promise resolves while other code is running?",
    "Python": "How do you structure a larger Python project, and how do you manage its dependencies?",
    "Java": "How does garbage collection work in the JVM, and what can cause a memory leak in Java anyway?",
    "Spring Boot": "How does dependency injection work in Spring Boot, and how would you test a service in isolation?",
    "Node.js": "Why is Node.js good at I/O-heavy work, and what happens if you run CPU-heavy code in it?",
    "Docker": "What is the difference between an image and a container, and how do you keep images small?",
    "Kubernetes": "What problem do Deployments and Services solve in Kubernetes?",
    "PostgreSQL": "How would you find out why a PostgreSQL query is slow, and when does an index not help?",
    "SQL": "What is the difference between an INNER JOIN and a LEFT JOIN? When would you use GROUP BY with HAVING?",
    "MongoDB": "When would you choose a document database like MongoDB over a relational one?",
    "Redis": "What would you use Redis for, and what happens to the data if the server restarts?",
    "REST APIs": "How do you design a REST API: resources, status codes, versioning and error responses?",
    "GraphQL": "What are the advantages of GraphQL over REST, and what is the N+1 problem?",
    "Git": "How do you work with branches and pull requests in a team, and how do you resolve a merge conflict?",
    "CI/CD": "What does a good CI/CD pipeline check before code reaches production?",
    "AWS": "Which AWS services would you use to host a simple web application, and why?",
    "Azure": "Which Azure services would you use to host a simple web application, and why?",
    "Flask": "How do you structure a Flask application that grows beyond one file?",
    "Django": "How does the Django ORM avoid or cause extra queries, and how would you spot them?",
    "FastAPI": "How does FastAPI use type hints for validation, and when would you use async endpoints?",
    "Next.js": "When would you render a page on the server in Next.js instead of in the browser?",
    "Angular": "How do components, services and dependency injection fit together in Angular?",
    "Vue.js": "How does Vue's reactivity work, and when would you use a computed property?",
    "Kotlin": "What does Kotlin's null safety change compared to Java?",
    "Linux": "How would you find out which process is using too much memory or a port on a Linux server?",
    "Jest": "How do you decide what to unit test, and when do you use mocks?",
    "Kafka": "When would you use a message broker like Kafka instead of a direct API call?",
    "Terraform": "What is Terraform state, and why does it matter in a team?",
    "C#": "What is the difference between a value type and a reference type in C#?",
    ".NET": "How does dependency injection work in ASP.NET Core?",
}

BEHAVIOURAL = [
    ("beh:conflict", "Tell us about a disagreement in a team and how you handled it."),
    ("beh:mistake", "Tell us about a mistake you made and what you learned from it."),
    ("beh:deadline", "Tell us about a time you had to deliver under time pressure."),
]

QUESTIONS_TO_ASK = [
    "What does a typical week in this role look like?",
    "What would you expect me to have achieved after the first three months?",
    "How is the team organised, and who would I work with most?",
    "How do you review, test and release code?",
    "How do new team members get onboarded and supported?",
]


def _evidence(profile: CandidateProfile, skill: str) -> str | None:
    found = builder.best_evidence(profile, skill)
    return f"{found[0]}: {found[1]}" if found else None


def _recent_places(profile: CandidateProfile) -> list[str]:
    places = [e.company for e in builder._sorted_experiences(profile)[:2]]
    places += [p.name for p in profile.projects[:1]]
    return places


def _introduction(profile: CandidateProfile, ctx: JobContext, matched: list[str]) -> PrepQuestion:
    points = []
    if profile.headline:
        points.append(profile.headline)
    current = builder._current_experience(profile)
    if current:
        points.append(f"Currently {current.title} at {current.company}.")
    for edu in profile.education:
        if edu.status == EducationStatus.IN_PROGRESS:
            expected = f", expected {edu.end_date.strftime('%B %Y')}" if edu.end_date else ""
            points.append(f"Studying {edu.degree} at {edu.institution}{expected}.")
            break
    if matched:
        points.append("Connect it to the role: " + ", ".join(matched[:3]) + ".")
    return PrepQuestion(
        key="intro",
        category="introduction",
        question="Tell us about yourself.",
        reason="Almost every interview starts here. Keep it to about two minutes and end with why this role.",
        talking_points=points,
    )


def _motivation(profile: CandidateProfile, ctx: JobContext, matched: list[str]) -> PrepQuestion:
    points = []
    if matched:
        points.append("The role asks for " + ", ".join(matched[:4]) + ", which you have worked with.")
    title = ctx.title.lower()
    target = next((t for t in profile.target_titles if t.lower() in title), None)
    if target:
        points.append(f"It is the kind of role you are looking for ({target}).")
    if ctx.responsibilities:
        points.append("Pick a task from the posting that interests you and say why.")
    points.append(
        f"Add what attracts you to {ctx.company}. JobPilot has no information about the company, so this has to "
        "come from your own research."
    )
    return PrepQuestion(
        key="motivation",
        category="motivation",
        question=f"Why do you want to work as {ctx.title} at {ctx.company}?",
        reason="Interviewers check that you know the role and the company.",
        talking_points=points,
    )


def _gap(skill: str, required: bool, have: set[str]) -> PrepGap:
    credit, via = coverage(skill, have)
    related = via if credit > 0 and via != skill else None
    if related:
        suggestion = (
            f"Your profile shows {related}, which is related. Explain what transfers and how you would close the gap."
        )
    else:
        suggestion = (
            f"Your profile does not show {skill}. Say so honestly and explain how you would learn it. "
            "If you have used it, add it to your profile."
        )
    return PrepGap(skill=skill, required=required, related=related, suggestion=suggestion)


def build_prep(profile: CandidateProfile, ctx: JobContext) -> PrepContent:
    have = builder.claimable_skills(profile)
    matched = builder.matched_skills(profile, ctx)
    questions = [_introduction(profile, ctx, matched), _motivation(profile, ctx, matched)]

    for skill in [s for s in matched if s in ctx.required][:MAX_EXPERIENCE]:
        evidence = _evidence(profile, skill)
        questions.append(
            PrepQuestion(
                key=f"exp:{skill}",
                category="experience",
                question=f"Tell us about something you built with {skill}.",
                reason=f"{skill} is a required skill for this role.",
                talking_points=[
                    *([evidence] if evidence else []),
                    "Explain the problem, your part, the decisions you made and the result.",
                ],
            )
        )

    for i, task in enumerate(ctx.responsibilities[:MAX_TASKS]):
        task = task.strip()[:200]
        points = [e for e in (_evidence(profile, s) for s in find_skills(task) if s in have) if e][:2]
        points.append("Relate it to a similar task from your experience or projects, then describe your approach.")
        questions.append(
            PrepQuestion(
                key=f"task:{i}",
                category="role",
                question=f"This role includes: “{task}”. How would you approach it?",
                reason="It is one of the main tasks in the job posting.",
                talking_points=list(dict.fromkeys(points)),
            )
        )

    technical = [s for s in matched if s in TECHNICAL][:MAX_TECHNICAL]
    for skill in technical:
        evidence = _evidence(profile, skill)
        questions.append(
            PrepQuestion(
                key=f"tech:{skill}",
                category="technical",
                question=TECHNICAL[skill],
                reason=f"A common {skill} question; the role asks for {skill}.",
                talking_points=[
                    "Explain the concept first, then give an example.",
                    *([f"Example from {evidence}"] if evidence else []),
                ],
            )
        )

    missing_required = [s for s in ctx.required if s not in have]
    missing_optional = [s for s in ctx.optional if s not in have and s not in ctx.required]
    gaps = [_gap(s, True, have) for s in missing_required] + [_gap(s, False, have) for s in missing_optional]
    for gap in [g for g in gaps if g.required][:MAX_GAPS]:
        questions.append(
            PrepQuestion(
                key=f"gap:{gap.skill}",
                category="gap",
                question=f"The role asks for {gap.skill}. What is your experience with it?",
                reason=f"{gap.skill} is required for this role and your profile does not show it.",
                talking_points=[gap.suggestion],
            )
        )

    places = _recent_places(profile)
    hint = f"Pick a real example, e.g. from {' or '.join(places)}." if places else "Pick a real example."
    for key, question in BEHAVIOURAL:
        questions.append(
            PrepQuestion(
                key=key,
                category="behavioural",
                question=question,
                reason="A common behavioural question.",
                talking_points=[hint, "Situation, task, what you did, result (STAR)."],
            )
        )

    return PrepContent(
        job_title=ctx.title,
        company=ctx.company,
        questions=questions,
        gaps=gaps,
        questions_to_ask=list(QUESTIONS_TO_ASK),
    )
