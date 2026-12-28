"""The fit and review reports, and the warning about numbers without a source."""

import re
from collections import Counter
from collections.abc import Iterable, Iterator
from dataclasses import dataclass

from resume_tailor.domain.document import ResumeDocument
from resume_tailor.domain.evidence import CoverageVerdict, FitReport
from resume_tailor.domain.records import Achievement, CareerProfile

_NUMBER = re.compile(r"\d+(?:[.,]\d+)*")
_THOUSANDS = re.compile(r"\d{1,3}(?:,\d{3})+(?:\.\d+)?")
_WORDS = ["zero", "one", "two", "three", "four", "five", "six"] + [
    "seven",
    "eight",
    "nine",
    "ten",
    "eleven",
    "twelve",
]
_WORD = re.compile(rf"\b({'|'.join(_WORDS)})\b", re.IGNORECASE)


@dataclass(frozen=True)
class WrittenText:
    """One piece of written text, where it appears and what it cites."""

    location: str
    text: str
    achievement_ids: tuple[str, ...]


@dataclass(frozen=True)
class UnsupportedNumber:
    location: str
    number: str

    @property
    def warning(self) -> str:
        return f"{self.location}: {self.number} does not appear in the cited achievements"


def _written_texts(document: ResumeDocument) -> Iterator[WrittenText]:
    for name, item in (("headline", document.headline), ("summary", document.summary)):
        yield WrittenText(name, item.text, tuple(item.achievement_ids))
    for job in document.experiences:
        for position, bullet in enumerate(job.bullets, 1):
            ids = dict.fromkeys([bullet.primary_achievement_id, *bullet.supporting_achievement_ids])
            yield WrittenText(f"{job.experience_id}, bullet {position}", bullet.text, tuple(ids))


def _digits(text: str) -> list[str]:
    """Numbers written in digits, without thousands separators."""
    return [
        number.replace(",", "") if _THOUSANDS.fullmatch(number) else number
        for number in _NUMBER.findall(text)
    ]


def _source_numbers(achievements: Iterable[Achievement]) -> set[str]:
    numbers = set()
    for a in achievements:
        text = "\n".join([a.context, a.action, a.result or "", *a.technologies, *a.competencies])
        numbers.update(_digits(text))
        numbers.update(str(_WORDS.index(word.lower())) for word in _WORD.findall(text))
    return numbers


def find_unsupported_numbers(
    document: ResumeDocument, achievements: list[Achievement], years: int | None
) -> list[UnsupportedNumber]:
    """`years` is the calculated experience, which the summary may state."""
    by_id = {a.id: a for a in achievements}
    found = []
    for item in _written_texts(document):
        allowed = _source_numbers(by_id[id] for id in item.achievement_ids)
        if item.location == "summary" and years is not None:
            allowed.add(str(years))
        for number in dict.fromkeys(_digits(item.text)):
            if number not in allowed:
                found.append(UnsupportedNumber(item.location, number))
    return found


def render_review(
    document: ResumeDocument,
    achievements: list[Achievement],
    unsupported: list[UnsupportedNumber],
) -> str:
    by_id = {a.id: a for a in achievements}
    lines = [
        "# Review report",
        "",
        "**The wording below is not automatically verified.** Code checked that every citation, "
        "job title and skill exists in your records, and flagged numbers without a source. "
        "Compare each text with its sources before you send the resume.",
        "",
    ]
    for item in _written_texts(document):
        lines += [
            f"## {item.location[0].upper()}{item.location[1:]}",
            "",
            f"> {_line(item.text)}",
            "",
        ]
        lines += [
            f"**Warning:** {n.number} does not appear in the cited achievements.\n"
            for n in unsupported
            if n.location == item.location
        ]
        for id in item.achievement_ids:
            a = by_id[id]
            lines += [
                f"- **{id}**",
                f"  - Context: {_line(a.context)}",
                f"  - Action: {_line(a.action)}",
                f"  - Result: {_line(a.result) if a.result else 'not recorded'}",
            ]
            if a.technologies or a.competencies:
                lines.append(f"  - Skills: {', '.join([*a.technologies, *a.competencies])}")
        lines.append("")
    if document.skill_groups:
        lines += ["## Skills", ""]
        for group in document.skill_groups:
            for skill in group.skills:
                lines.append(f"- {group.name}: {skill.name} ({', '.join(skill.achievement_ids)})")
        lines.append("")
    return "\n".join(lines)


def _line(text: str) -> str:
    return " ".join(text.split())


def render_fit_report(report: FitReport, profile: CareerProfile) -> str:
    """Gaps first, then every requirement with its evidence, most important first."""
    employers = {e.id: e.employer for e in profile.experiences}
    sources = {a.id: (employers[a.experience_id], a.action) for a in profile.achievements}
    for e in profile.education:
        degree = f"{e.degree}, {e.field}" if e.field else e.degree
        sources[e.id] = (e.institution, f"{degree} (dates: {e.period})")
    verdicts = {c.requirement_id: c.verdict for c in report.coverage}
    ordered = sorted(report.requirements, key=lambda r: -r.priority)
    lines = [
        "# Fit report",
        "",
        "A language model found these requirements and judged the evidence. "
        "A match means your records cover the subject. It does not consider the years or level "
        "a job asks for; those are shown beside the verdict for you to compare.",
        "",
        "| Verdict | Requirements |",
        "|---|---|",
    ]
    counts = Counter(verdicts.values())
    lines += [f"| {verdict.value} | {counts[verdict]} |" for verdict in CoverageVerdict]

    lines += ["", "## Gaps", ""]
    gaps = [
        r
        for r in ordered
        if verdicts[r.id] in (CoverageVerdict.MISSING, CoverageVerdict.UNVERIFIED)
    ]
    lines += [f"- **{verdicts[r.id].value}**: {_line(r.description)}" for r in gaps]
    if not gaps:
        lines.append("Every requirement has direct or transferable evidence.")

    lines += ["", "## Requirements", ""]
    for r in ordered:
        category = r.category.value.replace("_", "-")
        lines += [
            f"### {_line(r.description)}",
            "",
            f"**{verdicts[r.id].value}** | {category} | priority {r.priority} of 5"
            + (f" | asks for: {_line(r.expected_depth)}" if r.expected_depth else ""),
            "",
        ]
        matches = [m for m in report.matches if m.requirement_id == r.id]
        for m in sorted(matches, key=lambda m: -m.relevance_score):
            source, record = sources[m.record_id]
            lines += [
                f"- **{m.record_id}** ({source}): "
                f"{m.evidence_type.value}, relevance {m.relevance_score:.2f}",
                f"  - Record: {_line(record)}",
                f"  - Why: {_line(m.rationale)}",
            ]
        if matches:
            lines.append("")
    return "\n".join(lines).rstrip() + "\n"
