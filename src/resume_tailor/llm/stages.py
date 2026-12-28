"""The stages that use the model. Each is a plain function that returns domain types."""

import re
from collections import Counter
from importlib.resources import files

from pydantic import Field

from resume_tailor.domain.base import StrictModel
from resume_tailor.domain.content import (
    BulletKind,
    BulletPlan,
    GeneratedExperienceContent,
    GroundedText,
    ResumeBullet,
    Skill,
    SkillGroup,
)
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
from resume_tailor.domain.records import Achievement, Education, Experience
from resume_tailor.domain.run import ErrorCode, ResumeTailorError
from resume_tailor.llm.client import IncompleteReplyError, LlmClient, ask, delimit
from resume_tailor.selection import usable_matches

DECOMPOSITION = "decomposition"
RANKING = "ranking"
TITLE = "title"
BULLET = "bullet"
SKILLS = "skills"
SUMMARY = "summary"
HEADLINE = "headline"
MAX_TOKENS = {
    DECOMPOSITION: 2000,
    RANKING: 1500,
    TITLE: 300,
    BULLET: 600,
    SKILLS: 1000,
    SUMMARY: 600,
    HEADLINE: 300,
}
MAX_GROUP_NAME = 40
MAX_AREAS = 3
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


class _Title(StrictModel):
    title: str


class _Bullet(StrictModel):
    text: str


class _Group(StrictModel):
    name: str
    skills: list[str]


class _Groups(StrictModel):
    groups: list[_Group]


class _Grounded(StrictModel):  # GroundedText, without limits that strict schemas may not support
    text: str
    achievement_ids: list[str]


class _Headline(StrictModel):
    title: str
    areas: list[str]
    achievement_ids: list[str]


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
    return "\n".join([f"- id: {achievement.id}", *_achievement_facts(achievement)])


def _achievement_facts(achievement: Achievement) -> list[str]:
    fields = {
        "context": achievement.context,
        "action": achievement.action,
        "result": achievement.result or "not recorded",
        "technologies": ", ".join(achievement.technologies),
        "competencies": ", ".join(achievement.competencies),
    }
    return [f"  {name}: {' '.join(value.split())}" for name, value in fields.items() if value]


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


# --- Stage 4b: titles and bullets ---


def write_experience(
    client: LlmClient,
    job: Experience,
    plans: list[BulletPlan],
    report: FitReport,
    achievements: list[Achievement],
) -> tuple[GeneratedExperienceContent, list[str]]:
    """Return the job's title and one bullet per plan, with any warnings."""
    title, warnings = _choose_title(client, job, report.requirements)
    by_id = {a.id: a for a in achievements}
    content = GeneratedExperienceContent(
        experience_id=job.id,
        displayed_title=title,
        bullets=[_write_bullet(client, plan, report, by_id) for plan in plans],
    )
    return content, warnings


def _choose_title(
    client: LlmClient, job: Experience, requirements: list[JobRequirement]
) -> tuple[str, list[str]]:
    if len(job.allowed_titles) == 1:
        return job.allowed_titles[0], []

    def check(reply: _Title) -> None:
        if reply.title not in job.allowed_titles:
            raise ValueError(f"the title must be one of: {'; '.join(job.allowed_titles)}")

    user = f"{_describe_requirements(requirements)}\n\n{_list('titles', job.allowed_titles)}"
    try:
        reply = ask(client, TITLE, _prompt(TITLE), user, _Title, MAX_TOKENS[TITLE], check)
    except ResumeTailorError as error:
        if error.error.code != ErrorCode.LLM_OUTPUT_INVALID:
            raise
        return job.official_title, [
            f"{job.id}: the model chose no allowed title, so '{job.official_title}' is used."
        ]
    return reply.title, []


def _write_bullet(
    client: LlmClient, plan: BulletPlan, report: FitReport, by_id: dict[str, Achievement]
) -> ResumeBullet:
    ids = [plan.primary_achievement_id, *plan.supporting_achievement_ids]
    facts = "\n\n".join("\n".join(_achievement_facts(by_id[id])) for id in ids)
    user = delimit("achievements", facts)
    prompt = "bullet_overall"
    if plan.kind == BulletKind.TARGETED:
        prompt = BULLET
        types = {m.requirement_id: m.evidence_type for m in usable_matches(report, ids[0])}
        matched = [r for r in report.requirements if r.id in types]
        user = f"{_describe_requirements(matched, types)}\n\n{user}"

    reply = ask(
        client,
        BULLET,
        _prompt(prompt),
        user,
        _Bullet,
        MAX_TOKENS[BULLET],
        lambda reply: _check_visible_text(reply.text, ids),
    )
    text = _one_line(reply.text).rstrip(".") + "."  # the model is not consistent about this
    return ResumeBullet(text=text, **plan.model_dump(exclude={"experience_id"}))


def _describe_requirements(
    requirements: list[JobRequirement], types: dict[str, EvidenceType] | None = None
) -> str:
    """Leaves out expected_depth, so that a requested level is never written as a fact."""
    lines = []
    for r in requirements:
        line = _one_line(r.description)
        if r.technologies:
            line += f" (technologies: {', '.join(r.technologies)})"
        lines.append(f"{line} [{types[r.id].value}]" if types else line)
    return _list("requirements", lines)


def _list(tag: str, items: list[str]) -> str:
    return delimit(tag, "\n".join(f"- {item}" for item in items))


def _one_line(text: str) -> str:
    return " ".join(text.split())


def _check_visible_text(text: str, ids: list[str]) -> None:
    if not text.strip():
        raise ValueError("the text is empty")
    if any(id in text for id in ids):
        raise ValueError("the text must not contain achievement IDs")


# --- Stage 5: skills ---


def write_skills(
    client: LlmClient, report: FitReport, achievements: list[Achievement]
) -> list[SkillGroup]:
    """Group recorded skills. Every one that a requirement names is included."""
    recorded = _recorded_skills(achievements)
    if not recorded:
        return []

    def check(reply: _Groups) -> None:
        names = [name for group in reply.groups for name in group.skills]
        if unknown := sorted(set(names) - recorded.keys()):
            raise ValueError(f"these names are not in the list of skills: {', '.join(unknown)}")
        if repeated := [name for name, count in Counter(names).items() if count > 1]:
            raise ValueError(f"these skills appear more than once: {', '.join(repeated)}")
        for group in reply.groups:
            if not group.name.strip() or len(group.name.strip()) > MAX_GROUP_NAME:
                raise ValueError(f"a group name needs 1 to {MAX_GROUP_NAME} characters")
            if not group.skills:
                raise ValueError(f"the group '{group.name}' has no skills")

    reply = ask(
        client,
        SKILLS,
        _prompt(SKILLS),
        f"{_describe_requirements(report.requirements)}\n\n{_list('skills', list(recorded))}",
        _Groups,
        MAX_TOKENS[SKILLS],
        check,
    )
    groups = [(_one_line(group.name), list(group.skills)) for group in reply.groups]
    shown = {name for _, names in groups for name in names}
    left_out = [
        name for name in recorded if name not in shown and _is_named(name, report.requirements)
    ]
    if left_out and not groups:
        groups.append(("Skills", []))
    if left_out:
        groups[-1][1].extend(left_out)
    return [
        SkillGroup(name=group, skills=[Skill(name=n, achievement_ids=recorded[n]) for n in names])
        for group, names in groups
    ]


def _recorded_skills(achievements: list[Achievement]) -> dict[str, list[str]]:
    """Each skill with the achievements that record it, in KB order.

    If a skill is spelled with different capitals, only the first spelling is used.
    """
    recorded: dict[str, list[str]] = {}
    spelling: dict[str, str] = {}
    for a in achievements:
        for name in dict.fromkeys([*a.technologies, *a.competencies]):
            if spelling.setdefault(name.casefold(), name) == name:
                recorded.setdefault(name, []).append(a.id)
    return recorded


def _is_named(skill: str, requirements: list[JobRequirement]) -> bool:
    # "+" and "#" count as part of a word, so that "C" is not found in "C++" or "C#".
    pattern = re.compile(rf"(?<!\w){re.escape(skill)}(?![\w+#])", re.IGNORECASE)
    return any(
        pattern.search(text) for r in requirements for text in (r.description, *r.technologies)
    )


# --- Stages 6 and 7: summary and headline ---


def write_summary(
    client: LlmClient,
    report: FitReport,
    selected: list[Achievement],
    titles: list[str],
    years: int,
) -> GroundedText:
    def check(reply: _Grounded) -> None:
        _check_citations(reply.achievement_ids, selected)
        _check_visible_text(reply.text, [a.id for a in selected])

    work = delimit("years_of_work", f"{years} in total, across all jobs")
    user = f"{_writing_input(report, selected, titles)}\n\n{work}"
    reply = ask(client, SUMMARY, _prompt(SUMMARY), user, _Grounded, MAX_TOKENS[SUMMARY], check)
    return GroundedText(text=_one_line(reply.text), achievement_ids=reply.achievement_ids)


def write_headline(
    client: LlmClient, report: FitReport, selected: list[Achievement], titles: list[str]
) -> GroundedText:
    """The model chooses the parts and code joins them, so the title is always an allowed one."""

    def check(reply: _Headline) -> None:
        _check_citations(reply.achievement_ids, selected)
        if reply.title not in titles:
            raise ValueError(f"the title must be one of: {'; '.join(titles)}")
        if not 1 <= len(reply.areas) <= MAX_AREAS:
            raise ValueError(f"1 to {MAX_AREAS} areas are needed")
        for area in reply.areas:
            _check_visible_text(area, [a.id for a in selected])

    user = _writing_input(report, selected, titles)
    reply = ask(client, HEADLINE, _prompt(HEADLINE), user, _Headline, MAX_TOKENS[HEADLINE], check)
    *others, last = [_restore_capitals(_one_line(area), selected) for area in reply.areas]
    areas = f"{', '.join(others)} and {last}" if others else last
    return GroundedText(
        text=f"{reply.title} focused on {areas}", achievement_ids=reply.achievement_ids
    )


def _restore_capitals(area: str, selected: list[Achievement]) -> str:
    """Spell names and abbreviations as recorded: "api design" becomes "API design"."""
    names = [word for a in selected for name in a.technologies for word in name.split()]
    # In a competency such as "Data modeling", the first capital says nothing.
    names += [
        w for a in selected for c in a.competencies for w in c.split() if w[1:] != w[1:].lower()
    ]
    recorded = {name.casefold(): name for name in names}
    return " ".join(recorded.get(word.casefold(), word) for word in area.split())


def _writing_input(report: FitReport, selected: list[Achievement], titles: list[str]) -> str:
    achievements = "\n".join(_describe_achievement(a) for a in selected)
    return "\n\n".join(
        [
            _describe_requirements(report.requirements),
            _list("titles", titles),
            delimit("achievements", achievements),
        ]
    )


def _check_citations(ids: list[str], selected: list[Achievement]) -> None:
    if not ids:
        raise ValueError("at least one achievement ID is needed")
    if unknown := sorted(set(ids) - {a.id for a in selected}):
        raise ValueError(f"these achievement IDs were not in the list: {', '.join(unknown)}")
    if len(ids) != len(set(ids)):
        raise ValueError("each achievement ID may appear only once")
