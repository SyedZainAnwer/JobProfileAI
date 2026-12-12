"""Import every model here so Alembic autogenerate sees the full metadata."""

from app.models.application import Application, ApplicationEvent, Reminder
from app.models.collection_run import COUNTER_FIELDS, CollectionRun, CollectionRunSource
from app.models.document import ApplicationDocument
from app.models.enums import (
    CLOSED_STATUSES,
    DEGREE_RANK,
    LANGUAGE_RANK,
    AnalysisMethod,
    ApplicationEventType,
    ApplicationStatus,
    DegreeLevel,
    DocumentSource,
    DocumentType,
    EducationStatus,
    EmploymentType,
    LanguageLevel,
    Recommendation,
    ReminderKind,
    RunStatus,
    RunTrigger,
    Seniority,
    SkillLevel,
    WorkMode,
)
from app.models.interview import InterviewPrep
from app.models.job import Job
from app.models.job_source import JobSource
from app.models.matching import JobAnalysis, JobMatch, JobSkill, SavedJob
from app.models.profile import (
    CandidateProfile,
    CvDocument,
    ProfileEducation,
    ProfileExperience,
    ProfileLanguage,
    ProfileProject,
    ProfileSkill,
)
from app.models.setting import AppSetting
from app.models.user import User

__all__ = [
    "CLOSED_STATUSES",
    "COUNTER_FIELDS",
    "DEGREE_RANK",
    "LANGUAGE_RANK",
    "AnalysisMethod",
    "AppSetting",
    "Application",
    "ApplicationDocument",
    "ApplicationEvent",
    "ApplicationEventType",
    "ApplicationStatus",
    "CandidateProfile",
    "CollectionRun",
    "CollectionRunSource",
    "CvDocument",
    "DegreeLevel",
    "DocumentSource",
    "DocumentType",
    "EducationStatus",
    "EmploymentType",
    "InterviewPrep",
    "Job",
    "JobAnalysis",
    "JobMatch",
    "JobSkill",
    "JobSource",
    "LanguageLevel",
    "ProfileEducation",
    "ProfileExperience",
    "ProfileLanguage",
    "ProfileProject",
    "ProfileSkill",
    "Recommendation",
    "Reminder",
    "ReminderKind",
    "RunStatus",
    "RunTrigger",
    "SavedJob",
    "Seniority",
    "SkillLevel",
    "User",
    "WorkMode",
]
