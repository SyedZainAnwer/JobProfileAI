"""Import every model here so Alembic autogenerate sees the full metadata."""

from app.models.collection_run import COUNTER_FIELDS, CollectionRun, CollectionRunSource
from app.models.document import ApplicationDocument
from app.models.enums import (
    DEGREE_RANK,
    LANGUAGE_RANK,
    AnalysisMethod,
    DegreeLevel,
    DocumentSource,
    DocumentType,
    EducationStatus,
    EmploymentType,
    LanguageLevel,
    Recommendation,
    RunStatus,
    RunTrigger,
    Seniority,
    SkillLevel,
    WorkMode,
)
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
    "COUNTER_FIELDS",
    "DEGREE_RANK",
    "LANGUAGE_RANK",
    "AnalysisMethod",
    "AppSetting",
    "ApplicationDocument",
    "CandidateProfile",
    "CollectionRun",
    "CollectionRunSource",
    "CvDocument",
    "DegreeLevel",
    "DocumentSource",
    "DocumentType",
    "EducationStatus",
    "EmploymentType",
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
    "RunStatus",
    "RunTrigger",
    "SavedJob",
    "Seniority",
    "SkillLevel",
    "User",
    "WorkMode",
]
