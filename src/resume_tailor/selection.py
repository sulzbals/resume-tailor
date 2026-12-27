"""Deterministic choice and ordering of records."""

from collections import Counter
from collections.abc import Callable
from typing import TypeVar

from resume_tailor.domain.config import RecordSelection, SelectionMode
from resume_tailor.domain.records import Education, Experience, Publication
from resume_tailor.domain.run import ErrorCode, ResumeTailorError

STAGE = "static data"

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
