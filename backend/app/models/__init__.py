"""Import every model here so Alembic autogenerate sees the full metadata."""

from app.models.collection_run import COUNTER_FIELDS, CollectionRun, CollectionRunSource
from app.models.enums import EmploymentType, RunStatus, RunTrigger, Seniority, WorkMode
from app.models.job import Job
from app.models.job_source import JobSource
from app.models.setting import AppSetting
from app.models.user import User

__all__ = [
    "COUNTER_FIELDS",
    "AppSetting",
    "CollectionRun",
    "CollectionRunSource",
    "EmploymentType",
    "Job",
    "JobSource",
    "RunStatus",
    "RunTrigger",
    "Seniority",
    "User",
    "WorkMode",
]
