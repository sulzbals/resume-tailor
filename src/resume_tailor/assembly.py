"""Combine canonical facts with written content, and check every citation."""

from collections import Counter
from collections.abc import Iterable
from datetime import date

from resume_tailor.domain.config import RunConfig, SectionName, SectionPolicies
from resume_tailor.domain.content import GeneratedContent, GeneratedExperienceContent, SkillGroup
from resume_tailor.domain.document import ResumeDocument, ResumeExperience, SelectedCanonicalData
from resume_tailor.domain.records import Achievement, Experience
from resume_tailor.domain.run import ErrorCode, ResumeTailorError
from resume_tailor.kb import KbSnapshot
from resume_tailor.rendering.latex import Template
from resume_tailor.selection import (
    check_budget,
    order_experiences,
    select_education,
    select_publications,
)

STAGE = "assembly"
DOCUMENT_SCHEMA_VERSION = "1"


def _error(code: ErrorCode, message: str, ids: Iterable[str] = ()) -> ResumeTailorError:
    return ResumeTailorError(code, STAGE, message, list(ids))


def load_static_data(snapshot: KbSnapshot, sections: SectionPolicies) -> SelectedCanonicalData:
    profile = snapshot.profile
    return SelectedCanonicalData(
        kb_snapshot_id=snapshot.snapshot_id,
        contact=profile.contact if sections.contact.enabled else None,
        experiences=order_experiences(profile.experiences),
        education=select_education(profile.education, sections.education),
        publications=select_publications(profile.publications, sections.publications),
        achievement_index={a.id: a.experience_id for a in profile.achievements},
    )


def check_configuration(snapshot: KbSnapshot, config: RunConfig) -> None:
    """Find mistakes in the settings that depend on the records, before any text is written."""
    load_static_data(snapshot, config.sections)
    _enabled_sections(config)
    check_budget(snapshot.profile.experiences, config.bullets)


def years_of_experience(experiences: list[Experience], today: date) -> int:
    """Whole years worked, counting overlapping months once and only completed months."""
    this_month = today.year * 12 + today.month - 1
    months: set[int] = set()
    for job in experiences:
        end = _month_number(job.end_date) + 1 if job.end_date else this_month
        months.update(range(_month_number(job.start_date), min(end, this_month)))
    return len(months) // 12


def _month_number(value: str) -> int:
    year, month = value.split("-")
    return int(year) * 12 + int(month) - 1


def assemble(
    content: GeneratedContent,
    static: SelectedCanonicalData,
    achievements: list[Achievement],
    config: RunConfig,
    template: Template,
) -> tuple[ResumeDocument, list[str]]:
    """Return the document and any warnings about omitted sections."""
    written = _match_jobs(content.experiences, static.experiences)
    _check_text(content)
    _check_citations(content, static.achievement_index)
    _check_skills(content.skill_groups, achievements)
    order, warnings = _section_order(content, static, config, template)

    document = ResumeDocument(
        schema_version=DOCUMENT_SCHEMA_VERSION,
        template_id=template.manifest.id,
        template_version=template.manifest.version,
        language=config.language,
        contact=static.contact,
        headline=content.headline,
        summary=content.summary,
        skill_groups=content.skill_groups,
        experiences=[
            ResumeExperience(
                experience_id=job.id,
                employer=job.employer,
                location=job.location,
                start_date=job.start_date,
                end_date=job.end_date,
                displayed_title=written[job.id].displayed_title,
                bullets=written[job.id].bullets,
            )
            for job in static.experiences
        ],
        education=static.education,
        publications=static.publications,
        section_order=order,
    )
    return document, warnings


def _match_jobs(
    written: list[GeneratedExperienceContent], jobs: list[Experience]
) -> dict[str, GeneratedExperienceContent]:
    by_id = {item.experience_id: item for item in written}
    known = {job.id: job for job in jobs}

    unknown = [id for id in by_id if id not in known]
    if unknown:
        raise _error(
            ErrorCode.UNSELECTED_RECORD_INCLUDED,
            "The content describes a job that is not in the knowledge base",
            unknown,
        )
    counts = Counter(item.experience_id for item in written)
    repeated = [id for id, count in counts.items() if count > 1]
    if repeated:
        raise _error(
            ErrorCode.DUPLICATE_RECORD_ID, "The content describes a job more than once", repeated
        )
    missing = [id for id in known if id not in by_id]
    if missing:
        raise _error(
            ErrorCode.MISSING_GENERATED_SECTION, "The content has no text for a job", missing
        )
    untitled = [id for id in known if by_id[id].displayed_title not in known[id].allowed_titles]
    if untitled:
        raise _error(
            ErrorCode.INVALID_DISPLAY_TITLE,
            "displayed_title must be one of the job's allowed_titles",
            untitled,
        )
    return by_id


def _check_text(content: GeneratedContent) -> None:
    for name, text in (("headline", content.headline.text), ("summary", content.summary.text)):
        if not text.strip():
            raise _error(ErrorCode.MISSING_GENERATED_SECTION, f"The {name} has no text")
    blank = [
        job.experience_id
        for job in content.experiences
        if any(not bullet.text.strip() for bullet in job.bullets)
    ]
    if blank:
        raise _error(ErrorCode.MISSING_GENERATED_SECTION, "A bullet has no text", blank)


def _check_citations(content: GeneratedContent, index: dict[str, str]) -> None:
    cited = {*content.headline.achievement_ids, *content.summary.achievement_ids}
    for group in content.skill_groups:
        for skill in group.skills:
            cited.update(skill.achievement_ids)
    foreign = set()
    for job in content.experiences:
        for bullet in job.bullets:
            ids = {bullet.primary_achievement_id, *bullet.supporting_achievement_ids}
            cited |= ids
            foreign |= {id for id in ids if index.get(id, job.experience_id) != job.experience_id}

    unknown = sorted(cited - index.keys())
    if unknown:
        raise _error(
            ErrorCode.INVALID_EVIDENCE_REFERENCE,
            "The content cites an achievement that is not in the knowledge base",
            unknown,
        )
    if foreign:
        raise _error(
            ErrorCode.INVALID_EVIDENCE_REFERENCE,
            "A bullet cites an achievement from another job",
            sorted(foreign),
        )


def _check_skills(groups: list[SkillGroup], achievements: list[Achievement]) -> None:
    recorded = {a.id: {*a.technologies, *a.competencies} for a in achievements}
    for group in groups:
        for skill in group.skills:
            unsupported = [id for id in skill.achievement_ids if skill.name not in recorded[id]]
            if unsupported:
                raise _error(
                    ErrorCode.UNSUPPORTED_SKILL,
                    f"'{skill.name}' is not recorded, with that exact spelling, "
                    "on an achievement cited for it",
                    unsupported,
                )


def _enabled_sections(config: RunConfig) -> list[SectionName]:
    """The enabled sections, after checking that section_order has each of them once."""
    repeated = [name for name, count in Counter(config.section_order).items() if count > 1]
    if repeated:
        raise _error(ErrorCode.INVALID_POLICY, f"section_order repeats: {', '.join(repeated)}")

    policies = config.sections
    disabled = {
        name
        for name, policy in (
            (SectionName.CONTACT, policies.contact),
            (SectionName.EDUCATION, policies.education),
            (SectionName.PUBLICATIONS, policies.publications),
        )
        if not policy.enabled
    }
    enabled = [name for name in SectionName if name not in disabled]
    absent = [name for name in enabled if name not in config.section_order]
    if absent:
        raise _error(
            ErrorCode.INVALID_POLICY,
            f"section_order leaves out an enabled section: {', '.join(absent)}",
        )
    return enabled


def _section_order(
    content: GeneratedContent,
    static: SelectedCanonicalData,
    config: RunConfig,
    template: Template,
) -> tuple[list[SectionName], list[str]]:
    enabled = _enabled_sections(config)
    records = {
        SectionName.SKILLS: content.skill_groups,
        SectionName.EDUCATION: static.education,
        SectionName.PUBLICATIONS: static.publications,
    }
    empty = [name for name in enabled if name in records and not records[name]]
    order = [name for name in config.section_order if name in enabled and name not in empty]

    unsupported = [name for name in order if name not in template.manifest.sections]
    if unsupported:
        raise _error(
            ErrorCode.UNSUPPORTED_TEMPLATE_SECTION,
            f"Template '{template.manifest.id}' cannot show: {', '.join(unsupported)}",
        )
    return order, [
        f"The {name} section is enabled but has no records, so it was left out." for name in empty
    ]
