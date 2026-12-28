"""Deterministic choice and ordering of records."""

from collections import Counter
from collections.abc import Callable
from typing import TypeVar

from resume_tailor.domain.config import BulletBudget, RecordSelection, SelectionMode
from resume_tailor.domain.content import BulletKind, BulletPlan
from resume_tailor.domain.evidence import EvidenceMatch, EvidenceType, FitReport
from resume_tailor.domain.records import Achievement, Education, Experience, Publication
from resume_tailor.domain.run import ErrorCode, ResumeTailorError

STAGE = "static data"
SELECTION = "selection"
EVIDENCE_FACTOR = {EvidenceType.DIRECT: 1.0, EvidenceType.TRANSFERABLE: 0.6}
MAX_OVERALL_SUPPORT = 3

Record = TypeVar("Record", Education, Publication)


def select_education(records: list[Education], policy: RecordSelection) -> list[Education]:
    def recency(record: Education) -> tuple:
        ongoing = record.start_date is not None and record.end_date is None
        return ongoing, record.end_date or ""

    return _select("education", records, policy, recency)


def select_publications(records: list[Publication], policy: RecordSelection) -> list[Publication]:
    return _select("publications", records, policy, lambda record: record.year)


def order_experiences(records: list[Experience]) -> list[Experience]:
    """Current jobs first, then by end and start date, newest first, with ties broken by ID."""
    return _newest_first(records, lambda r: (r.end_date is None, r.end_date or "", r.start_date))


def _newest_first(records: list, recency: Callable) -> list:
    # Sorting is stable, also in reverse, so equal records stay in ID order.
    return sorted(sorted(records, key=lambda r: r.id), key=recency, reverse=True)


def _select[Record: (Education, Publication)](
    section: str, records: list[Record], policy: RecordSelection, recency: Callable
) -> list[Record]:
    _check_options(section, policy)
    if not policy.enabled:
        return []
    if policy.mode == SelectionMode.ALL:
        return list(records)
    if policy.mode == SelectionMode.MOST_RECENT:
        return _newest_first(records, recency)[: policy.max_items]

    repeated = [id for id, count in Counter(policy.ids).items() if count > 1]
    if repeated:
        raise ResumeTailorError(
            ErrorCode.DUPLICATE_RECORD_ID, STAGE, f"sections.{section}.ids repeats an ID", repeated
        )
    by_id = {record.id: record for record in records}
    unknown = [id for id in policy.ids if id not in by_id]
    if unknown:
        raise ResumeTailorError(
            ErrorCode.UNKNOWN_RECORD_ID,
            STAGE,
            f"sections.{section}.ids names a record that is not in the knowledge base",
            unknown,
        )
    return [by_id[id] for id in policy.ids]


def _check_options(section: str, policy: RecordSelection) -> None:
    problem = None
    if policy.mode == SelectionMode.EXPLICIT_IDS and not policy.ids:
        problem = "mode explicit_ids needs ids"
    elif policy.mode != SelectionMode.EXPLICIT_IDS and policy.ids:
        problem = "ids can only be used with mode explicit_ids"
    elif policy.mode != SelectionMode.MOST_RECENT and policy.max_items is not None:
        problem = "max_items can only be used with mode most_recent"
    if problem:
        raise ResumeTailorError(ErrorCode.INVALID_POLICY, STAGE, f"sections.{section}: {problem}")


# --- Achievements (stage 4a) ---


def usable_matches(report: FitReport, achievement_id: str) -> list[EvidenceMatch]:
    """The matches that may justify a targeted bullet: direct or transferable."""
    return [
        m
        for m in report.matches
        if m.record_id == achievement_id and m.evidence_type in EVIDENCE_FACTOR
    ]


def check_budget(experiences: list[Experience], budget: BulletBudget) -> None:
    if budget.max_total < len(experiences):
        raise ResumeTailorError(
            ErrorCode.BULLET_BUDGET_TOO_SMALL,
            SELECTION,
            f"bullets.max_total is {budget.max_total}, but every one of the {len(experiences)} "
            f"jobs needs a bullet. Set it to at least {len(experiences)}",
        )


def select_achievements(
    report: FitReport,
    experiences: list[Experience],
    achievements: list[Achievement],
    budget: BulletBudget,
) -> list[BulletPlan]:
    """Plan the bullets of every job, following stage 4a in docs/stage-contracts.md.

    Plans follow the order of `experiences`, and each job's bullets the order of selection.
    `achievements` must be in KB order, which breaks ties.
    """
    check_budget(experiences, budget)
    priorities = {r.id: r.priority for r in report.requirements}
    values = {
        a.id: {
            m.requirement_id: priorities[m.requirement_id]
            * m.relevance_score
            * EVIDENCE_FACTOR[m.evidence_type]
            for m in usable_matches(report, a.id)
        }
        for a in achievements
    }
    covered: dict[str, float] = {}  # requirement ID -> value of its best selected match
    selected: dict[str, list[str]] = {job.id: [] for job in experiences}

    def gain(achievement: Achievement, best: dict[str, float]) -> float:
        added = sum(max(0, v - best.get(r, 0)) for r, v in values[achievement.id].items())
        return round(added, 9)  # so that rounding errors never decide a tie

    def add(achievement: Achievement) -> None:
        selected[achievement.experience_id].append(achievement.id)
        for requirement_id, value in values[achievement.id].items():
            covered[requirement_id] = max(value, covered.get(requirement_id, 0))

    # max() returns the first of equal items, which is the first in KB order.
    for job in experiences:
        usable = [a for a in achievements if a.experience_id == job.id and values[a.id]]
        if usable:
            add(max(usable, key=lambda a: gain(a, {})))

    overall = [job.id for job in experiences if not selected[job.id]]
    while sum(map(len, selected.values())) + len(overall) < budget.max_total:
        candidates = [
            a
            for a in achievements
            if a.id not in selected[a.experience_id]
            and len(selected[a.experience_id]) < budget.max_per_experience
        ]
        best = max(candidates, key=lambda a: gain(a, covered), default=None)
        if best is None or gain(best, covered) <= 0:
            break
        add(best)

    plans = []
    for job in experiences:
        if job.id in overall:
            ids = [a.id for a in achievements if a.experience_id == job.id]
            plans.append(
                BulletPlan(
                    experience_id=job.id,
                    kind=BulletKind.OVERALL,
                    primary_achievement_id=ids[0],
                    supporting_achievement_ids=ids[1 : 1 + MAX_OVERALL_SUPPORT],
                )
            )
        plans += [
            BulletPlan(experience_id=job.id, kind=BulletKind.TARGETED, primary_achievement_id=id)
            for id in selected[job.id]
        ]
    return plans
