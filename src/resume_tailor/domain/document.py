"""Selected canonical data and the assembled, renderer-ready resume."""

from typing import Literal

from pydantic import Field

from resume_tailor.domain.base import StrictModel, YearMonth
from resume_tailor.domain.config import SectionName
from resume_tailor.domain.content import GroundedText, ResumeBullet, SkillGroup
from resume_tailor.domain.records import ContactInfo, Education, Experience, Publication


class SelectedCanonicalData(StrictModel):
    kb_snapshot_id: str
    contact: ContactInfo | None
    experiences: list[Experience]
    education: list[Education]
    publications: list[Publication]
    # achievement ID -> experience ID, for checking references at assembly
    achievement_index: dict[str, str]


class ResumeExperience(StrictModel):
    experience_id: str
    employer: str
    location: str | None = None
    start_date: YearMonth
    end_date: YearMonth | None = None
    displayed_title: str
    bullets: list[ResumeBullet] = Field(min_length=1)


class ResumeDocument(StrictModel):
    schema_version: str
    template_id: str
    template_version: str
    language: Literal["en"]
    contact: ContactInfo | None
    headline: GroundedText
    summary: GroundedText
    skill_groups: list[SkillGroup]
    experiences: list[ResumeExperience]
    education: list[Education]
    publications: list[Publication]
    section_order: list[SectionName]  # rendered sections only
