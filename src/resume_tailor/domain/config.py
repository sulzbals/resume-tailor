"""Run configuration, separate from canonical facts."""

from enum import StrEnum
from typing import Literal

from pydantic import Field

from resume_tailor.domain.base import StrictModel


class SelectionMode(StrEnum):
    ALL = "all"
    EXPLICIT_IDS = "explicit_ids"
    MOST_RECENT = "most_recent"


class SectionToggle(StrictModel):
    enabled: bool = True


class RecordSelection(StrictModel):
    enabled: bool = True
    mode: SelectionMode = SelectionMode.ALL
    ids: list[str] = Field(default_factory=list)  # explicit_ids only
    max_items: int | None = Field(default=None, ge=1)  # most_recent only


class SectionPolicies(StrictModel):
    # Experiences are not configurable: every KB experience is always shown.
    contact: SectionToggle = Field(default_factory=SectionToggle)
    education: RecordSelection = Field(default_factory=RecordSelection)
    publications: RecordSelection = Field(default_factory=lambda: RecordSelection(enabled=False))


class SectionName(StrEnum):
    CONTACT = "contact"
    HEADLINE = "headline"
    SUMMARY = "summary"
    SKILLS = "skills"
    EXPERIENCES = "experiences"
    EDUCATION = "education"
    PUBLICATIONS = "publications"


class KnowledgeBaseConfig(StrictModel):
    type: Literal["filesystem"] = "filesystem"
    path: str


class RenderingConfig(StrictModel):
    template: str
    max_pages: int = Field(default=1, ge=1, le=2)


class BulletBudget(StrictModel):
    max_total: int = Field(default=14, ge=1)
    max_per_experience: int = Field(default=5, ge=1)


class LlmConfig(StrictModel):
    # The API key comes only from the LITELLM_API_KEY environment variable.
    base_url: str = "http://localhost:4000/v1"
    model: str = "GPT-OSS-20B"
    max_concurrency: int = Field(default=1, ge=1)
    timeout_seconds: int = Field(default=90, ge=1)


class RunConfig(StrictModel):
    knowledge_base: KnowledgeBaseConfig
    rendering: RenderingConfig
    llm: LlmConfig = Field(default_factory=LlmConfig)
    language: Literal["en"] = "en"
    bullets: BulletBudget = Field(default_factory=BulletBudget)
    sections: SectionPolicies = Field(default_factory=SectionPolicies)
    section_order: list[SectionName] = Field(default_factory=lambda: list(SectionName))


class RunRequest(StrictModel):
    job_description: str  # raw, untrusted text
    config: RunConfig
