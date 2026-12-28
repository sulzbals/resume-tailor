"""Run outcome: error codes, metadata and results."""

from datetime import datetime
from enum import StrEnum
from typing import Literal

from pydantic import Field

from resume_tailor.domain.base import StrictModel
from resume_tailor.domain.document import ResumeDocument
from resume_tailor.domain.evidence import FitReport


class ErrorCode(StrEnum):
    # Setup, checked before a run starts
    INVALID_CONFIG = "INVALID_CONFIG"
    KB_NOT_FOUND = "KB_NOT_FOUND"
    MISSING_API_KEY = "MISSING_API_KEY"
    # Input and KB
    INVALID_JOB_DESCRIPTION = "INVALID_JOB_DESCRIPTION"
    INVALID_CONTENT_FILE = "INVALID_CONTENT_FILE"
    INVALID_POLICY = "INVALID_POLICY"
    INCOMPATIBLE_SCHEMA = "INCOMPATIBLE_SCHEMA"
    INVALID_RECORD = "INVALID_RECORD"
    MISSING_REQUIRED_CONTACT = "MISSING_REQUIRED_CONTACT"
    DUPLICATE_RECORD_ID = "DUPLICATE_RECORD_ID"
    UNKNOWN_RECORD_ID = "UNKNOWN_RECORD_ID"
    EXPERIENCE_WITHOUT_ACHIEVEMENTS = "EXPERIENCE_WITHOUT_ACHIEVEMENTS"
    UNSUPPORTED_TEMPLATE_SECTION = "UNSUPPORTED_TEMPLATE_SECTION"
    # LLM stages
    LLM_REQUEST_FAILED = "LLM_REQUEST_FAILED"
    LLM_OUTPUT_INVALID = "LLM_OUTPUT_INVALID"
    # Selection and assembly
    BULLET_BUDGET_TOO_SMALL = "BULLET_BUDGET_TOO_SMALL"
    MISSING_GENERATED_SECTION = "MISSING_GENERATED_SECTION"
    UNSELECTED_RECORD_INCLUDED = "UNSELECTED_RECORD_INCLUDED"
    INVALID_DISPLAY_TITLE = "INVALID_DISPLAY_TITLE"
    INVALID_EVIDENCE_REFERENCE = "INVALID_EVIDENCE_REFERENCE"
    UNSUPPORTED_SKILL = "UNSUPPORTED_SKILL"
    # Rendering and compilation
    RENDER_FAILED = "RENDER_FAILED"
    COMPILATION_FAILED = "COMPILATION_FAILED"
    LAYOUT_CONSTRAINT_VIOLATION = "LAYOUT_CONSTRAINT_VIOLATION"


class RunError(StrictModel):
    code: ErrorCode
    stage: str
    message: str
    record_ids: list[str] = Field(default_factory=list)


class RunMetadata(StrictModel):
    run_id: str
    started_at: datetime
    kb_snapshot_id: str  # content hash of the KB files
    kb_commit: str | None = None  # if the KB is a git repository
    kb_schema_version: str
    template_id: str
    template_version: str
    model_id: str | None = None


class RunResult(StrictModel):
    status: Literal["succeeded", "failed"]
    metadata: RunMetadata | None = None  # None if the KB could not be loaded
    fit_report: FitReport | None = None
    document: ResumeDocument | None = None
    content_path: str | None = None  # saved GeneratedContent, editable
    tex_path: str | None = None
    pdf_path: str | None = None  # also set when only a layout check failed
    page_count: int | None = None
    stage_seconds: dict[str, float] = Field(default_factory=dict)  # LLM stages only
    warnings: list[str] = Field(default_factory=list)
    errors: list[RunError] = Field(default_factory=list)


class ResumeTailorError(Exception):
    """Stops a run and carries the structured error to report."""

    def __init__(
        self, code: ErrorCode, stage: str, message: str, record_ids: list[str] | None = None
    ) -> None:
        super().__init__(message)
        self.error = RunError(code=code, stage=stage, message=message, record_ids=record_ids or [])
