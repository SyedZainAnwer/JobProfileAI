from enum import StrEnum


class WorkMode(StrEnum):
    REMOTE = "remote"
    HYBRID = "hybrid"
    ONSITE = "onsite"
    UNKNOWN = "unknown"


class EmploymentType(StrEnum):
    FULL_TIME = "full_time"
    PART_TIME = "part_time"
    INTERNSHIP = "internship"
    WORKING_STUDENT = "working_student"
    CONTRACT = "contract"
    APPRENTICESHIP = "apprenticeship"
    UNKNOWN = "unknown"


class Seniority(StrEnum):
    INTERN = "intern"
    JUNIOR = "junior"
    MID = "mid"
    SENIOR = "senior"
    LEAD = "lead"
    UNKNOWN = "unknown"


class RunStatus(StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    SUCCESS = "success"
    PARTIAL = "partial"
    FAILED = "failed"


class RunTrigger(StrEnum):
    MANUAL = "manual"
    SCHEDULED = "scheduled"
    CLI = "cli"


class SkillLevel(StrEnum):
    BEGINNER = "beginner"
    INTERMEDIATE = "intermediate"
    ADVANCED = "advanced"
    EXPERT = "expert"


class LanguageLevel(StrEnum):
    """CEFR levels plus 'fluent' (treated like C1) and 'native'."""

    A1 = "a1"
    A2 = "a2"
    B1 = "b1"
    B2 = "b2"
    C1 = "c1"
    FLUENT = "fluent"
    C2 = "c2"
    NATIVE = "native"


LANGUAGE_RANK: dict[LanguageLevel, int] = {
    LanguageLevel.A1: 1,
    LanguageLevel.A2: 2,
    LanguageLevel.B1: 3,
    LanguageLevel.B2: 4,
    LanguageLevel.C1: 5,
    LanguageLevel.FLUENT: 5,
    LanguageLevel.C2: 6,
    LanguageLevel.NATIVE: 7,
}


class DegreeLevel(StrEnum):
    VOCATIONAL = "vocational"
    BACHELOR = "bachelor"
    MASTER = "master"
    PHD = "phd"
    OTHER = "other"


DEGREE_RANK: dict[DegreeLevel, int] = {
    DegreeLevel.OTHER: 0,
    DegreeLevel.VOCATIONAL: 1,
    DegreeLevel.BACHELOR: 2,
    DegreeLevel.MASTER: 3,
    DegreeLevel.PHD: 4,
}


class EducationStatus(StrEnum):
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    DISCONTINUED = "discontinued"
    UNKNOWN = "unknown"


class Recommendation(StrEnum):
    STRONG = "strong"
    GOOD = "good"
    POSSIBLE = "possible"
    LOW = "low"


class AnalysisMethod(StrEnum):
    RULES = "rules"
    LLM = "llm"


class DocumentType(StrEnum):
    CV = "cv"
    COVER_LETTER = "cover_letter"
    ANSWERS = "answers"


class DocumentSource(StrEnum):
    GENERATED = "generated"  # by the rules (optionally refined by the local LLM)
    EDITED = "edited"  # saved by the user as a new version
