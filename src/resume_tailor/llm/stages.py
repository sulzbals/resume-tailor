"""The stages that use the model. Each is a plain function that returns domain types."""

from importlib.resources import files

from pydantic import Field

from resume_tailor.domain.base import StrictModel
from resume_tailor.domain.evidence import (
    CoverageVerdict,
    EvidenceMatch,
    EvidenceType,
    FitReport,
    Importance,
    JobRequirement,
    RequirementCategory,
    RequirementCoverage,
)
from resume_tailor.domain.records import Achievement, Education
from resume_tailor.domain.run import ErrorCode, ResumeTailorError
from resume_tailor.llm.client import IncompleteReplyError, LlmClient, ask, delimit

DECOMPOSITION = "decomposition"
RANKING = "ranking"
MAX_TOKENS = {DECOMPOSITION: 2000, RANKING: 1500}
MAX_SPLITS = 2  # halves, then quarters

_PRIORITY = {
    Importance.CRITICAL: 5,
    Importance.HIGH: 4,
    Importance.MEDIUM: 3,
    Importance.LOW: 1,
}
_STRENGTH = [EvidenceType.DIRECT, EvidenceType.TRANSFERABLE, EvidenceType.UNVERIFIED]


# --- Reply shapes, private to these stages. Strict schemas need every field to be present. ---


class _Requirement(StrictModel):
    posting_text: str  # not kept; copying first helps the model rewrite the description
    description: str
    category: RequirementCategory
    importance: Importance
    technologies: list[str]
    expected_depth: str


class _Requirements(StrictModel):
    requirements: list[_Requirement]


class _Evidence(StrictModel):
    evidence_type: EvidenceType
    relevance_score: float = Field(ge=0, le=1)
    rationale: str


class _Match(_Evidence):
    achievement_id: str


class _Matches(StrictModel):
    matches: list[_Match]


class _EducationMatch(_Evidence):
    requirement_id: str
    education_id: str


class _EducationMatches(StrictModel):
    matches: list[_EducationMatch]


def _prompt(name: str) -> str:
    return (files("resume_tailor.llm") / "prompts" / f"{name}.md").read_text("utf-8")


# --- Stage 1: decomposition ---


def decompose(client: LlmClient, job_description: str) -> list[JobRequirement]:
    if not job_description.strip():
        raise _no_requirements("The job description is empty")

    def check(reply: _Requirements) -> None:
        if any(not item.description.strip() for item in reply.requirements):
            raise ValueError("every requirement needs a description")

    reply = ask(
        client,
        DECOMPOSITION,
        _prompt(DECOMPOSITION),
        delimit("job_description", job_description),
        _Requirements,
        MAX_TOKENS[DECOMPOSITION],
        check,
    )
    if not reply.requirements:
        raise _no_requirements("No requirements were found in the job description")
    return [
        JobRequirement(
            id=f"req-{number:02d}",
            description=item.description.strip(),
            category=item.category,
            priority=_priority(item.category, item.importance),
            technologies=item.technologies,
            expected_depth=item.expected_depth.strip() or None,
        )
        for number, item in enumerate(reply.requirements, 1)
    ]


def _no_requirements(message: str) -> ResumeTailorError:
    return ResumeTailorError(ErrorCode.INVALID_JOB_DESCRIPTION, DECOMPOSITION, message)


def _priority(category: RequirementCategory, importance: Importance) -> int:
    priority = _PRIORITY[importance]
    if category == RequirementCategory.MUST_HAVE:
        return max(priority, 4)
    if category == RequirementCategory.NICE_TO_HAVE:
        return min(priority, 2)
    return priority


# --- Stage 3: ranking ---


def rank(
    client: LlmClient,
    requirement: JobRequirement,
    achievements: list[Achievement],
    splits: int = 0,
) -> list[EvidenceMatch]:
    """Match one requirement to every achievement, dividing the list if a call is too long."""
    offered = {a.id for a in achievements}

    def check(reply: _Matches) -> None:
        ids = [match.achievement_id for match in reply.matches]
        if unknown := sorted(set(ids) - offered):
            raise ValueError(f"these achievement IDs were not in the list: {', '.join(unknown)}")
        if len(ids) != len(set(ids)):
            raise ValueError("each achievement may appear only once")

    try:
        reply = ask(
            client,
            RANKING,
            _prompt(RANKING),
            f"{_describe_requirement(requirement)}\n\n"
            + delimit("achievements", "\n".join(_describe_achievement(a) for a in achievements)),
            _Matches,
            MAX_TOKENS[RANKING],
            check,
            repeat_incomplete=False,
        )
    except IncompleteReplyError:
        if splits == MAX_SPLITS or len(achievements) == 1:
            raise
        middle = len(achievements) // 2
        return [
            match
            for part in (achievements[:middle], achievements[middle:])
            for match in rank(client, requirement, part, splits + 1)
        ]

    matches = {match.achievement_id: match for match in reply.matches}
    return [
        _evidence_match(requirement.id, a.id, matches[a.id])
        for a in achievements
        if a.id in matches and matches[a.id].relevance_score > 0
    ]


def _evidence_match(requirement_id: str, record_id: str, found: _Evidence) -> EvidenceMatch:
    return EvidenceMatch(
        requirement_id=requirement_id,
        record_id=record_id,
        evidence_type=found.evidence_type,
        relevance_score=found.relevance_score,
        rationale=found.rationale,
    )


def _describe_requirement(requirement: JobRequirement) -> str:
    """Leaves out expected_depth: a match is about the subject, not years or level."""
    lines = [requirement.description]
    if requirement.technologies:
        lines.append(f"Technologies: {', '.join(requirement.technologies)}")
    return delimit("requirement", "\n".join(lines))


def _describe_achievement(achievement: Achievement) -> str:
    fields = {
        "context": achievement.context,
        "action": achievement.action,
        "result": achievement.result or "not recorded",
        "technologies": ", ".join(achievement.technologies),
        "competencies": ", ".join(achievement.competencies),
    }
    lines = [f"  {name}: {' '.join(value.split())}" for name, value in fields.items() if value]
    return "\n".join([f"- id: {achievement.id}", *lines])


def rank_education(
    client: LlmClient, requirements: list[JobRequirement], education: list[Education]
) -> list[EvidenceMatch]:
    """Match all requirements to all education records in one call.

    Kept apart from achievements: listing both together made the model miss recorded skills.
    """
    if not education:
        return []
    known = {(r.id, e.id) for r in requirements for e in education}

    def check(reply: _EducationMatches) -> None:
        pairs = [(match.requirement_id, match.education_id) for match in reply.matches]
        if unknown := sorted(set(pairs) - known):
            listed = ", ".join(f"{r} with {e}" for r, e in unknown)
            raise ValueError(f"these pairs use IDs that were not in the lists: {listed}")
        if len(pairs) != len(set(pairs)):
            raise ValueError("each pair may appear only once")

    wanted = "\n".join(f"- id: {r.id}\n  {' '.join(r.description.split())}" for r in requirements)
    records = "\n".join(_describe_education(e) for e in education)
    reply = ask(
        client,
        RANKING,
        _prompt("education"),
        f"{delimit('requirements', wanted)}\n\n{delimit('education', records)}",
        _EducationMatches,
        MAX_TOKENS[RANKING],
        check,
    )
    return [
        _evidence_match(match.requirement_id, match.education_id, match)
        for match in reply.matches
        if match.relevance_score > 0
    ]


def _describe_education(record: Education) -> str:
    lines = [f"- id: {record.id}", f"  degree: {record.degree}"]
    if record.field:
        lines.append(f"  field: {record.field}")
    return "\n".join([*lines, f"  dates: {record.period}"])


# --- Coverage, derived in code ---


def build_fit_report(requirements: list[JobRequirement], matches: list[EvidenceMatch]) -> FitReport:
    """Give each requirement one verdict: its strongest evidence type, or missing."""
    ordered = [m for r in requirements for m in matches if m.requirement_id == r.id]
    coverage = []
    for requirement in requirements:
        own = [m for m in ordered if m.requirement_id == requirement.id]
        strongest = next((t for t in _STRENGTH if any(m.evidence_type == t for m in own)), None)
        supporting = sorted(
            (m for m in own if m.evidence_type == strongest), key=lambda m: -m.relevance_score
        )
        coverage.append(
            RequirementCoverage(
                requirement_id=requirement.id,
                verdict=CoverageVerdict(strongest) if strongest else CoverageVerdict.MISSING,
                record_ids=[m.record_id for m in supporting],
            )
        )
    return FitReport(requirements=requirements, matches=ordered, coverage=coverage)
