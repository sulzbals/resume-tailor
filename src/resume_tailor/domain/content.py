"""Bullet plans and generated text, always citing achievements."""

from enum import StrEnum

from pydantic import Field

from resume_tailor.domain.base import AchievementIds, StrictModel


class BulletKind(StrEnum):
    TARGETED = "targeted"
    OVERALL = "overall"


class BulletPlan(StrictModel):
    experience_id: str
    kind: BulletKind
    primary_achievement_id: str
    supporting_achievement_ids: list[str] = Field(default_factory=list)


class ResumeBullet(StrictModel):
    text: str
    kind: BulletKind
    primary_achievement_id: str
    supporting_achievement_ids: list[str] = Field(default_factory=list)


class GroundedText(StrictModel):
    text: str
    achievement_ids: AchievementIds


class Skill(StrictModel):
    name: str
    achievement_ids: AchievementIds


class SkillGroup(StrictModel):
    name: str
    skills: list[Skill] = Field(min_length=1)


class GeneratedExperienceContent(StrictModel):
    experience_id: str
    displayed_title: str
    bullets: list[ResumeBullet] = Field(min_length=1)


class GeneratedContent(StrictModel):  # also the format of an edited content file
    kb_snapshot_id: str | None = None  # snapshot it was generated from
    headline: GroundedText
    summary: GroundedText
    skill_groups: list[SkillGroup]
    experiences: list[GeneratedExperienceContent]
