"""Job requirements and the evidence matched to them."""

from enum import StrEnum

from pydantic import Field

from resume_tailor.domain.base import StrictModel


class RequirementCategory(StrEnum):
    MUST_HAVE = "must_have"
    RESPONSIBILITY = "responsibility"
    NICE_TO_HAVE = "nice_to_have"


class Importance(StrEnum):  # label chosen by the LLM; code sets priority
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class JobRequirement(StrictModel):
    id: str
    description: str
    category: RequirementCategory
    priority: int = Field(ge=1, le=5)  # 5 is most important
    technologies: list[str] = Field(default_factory=list)
    expected_depth: str | None = None  # as worded in the JD


class EvidenceType(StrEnum):
    DIRECT = "direct"
    TRANSFERABLE = "transferable"
    UNVERIFIED = "unverified"


class EvidenceMatch(StrictModel):  # irrelevant pairs produce no match
    requirement_id: str
    achievement_id: str
    evidence_type: EvidenceType
    relevance_score: float = Field(ge=0, le=1)
    rationale: str


class CoverageVerdict(StrEnum):
    DIRECT = "direct"
    TRANSFERABLE = "transferable"
    UNVERIFIED = "unverified"
    MISSING = "missing"


class RequirementCoverage(StrictModel):
    requirement_id: str
    verdict: CoverageVerdict  # strongest evidence type found
    achievement_ids: list[str] = Field(default_factory=list)


class FitReport(StrictModel):
    requirements: list[JobRequirement]
    matches: list[EvidenceMatch]
    coverage: list[RequirementCoverage]  # exactly one per requirement
