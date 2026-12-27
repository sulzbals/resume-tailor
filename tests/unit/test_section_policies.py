import random

import pytest

from resume_tailor.domain.config import RecordSelection
from resume_tailor.domain.records import Education, Experience, Publication
from resume_tailor.selection import order_experiences, select_education, select_publications


def edu(id, start=None, end=None):
    return Education(id=id, institution="i", degree="d", start_date=start, end_date=end)


def pub(id, year):
    return Publication(id=id, title="t", year=year, authors=["a"])


def job(id, start, end=None):
    return Experience(
        id=id,
        employer="x",
        start_date=start,
        end_date=end,
        official_title="t",
        allowed_titles=["t"],
    )


def ids(records):
    return [r.id for r in records]


EDUCATION = [
    edu("undated"),
    edu("tie-b", "2010-01", "2014-06"),
    edu("ongoing", "2022-09"),
    edu("tie-a", "2011-01", "2014-06"),
    edu("newest", None, "2020-07"),
]


def test_all_keeps_kb_order():
    assert ids(select_education(EDUCATION, RecordSelection())) == ids(EDUCATION)


def test_explicit_ids_use_the_listed_order():
    policy = RecordSelection(mode="explicit_ids", ids=["newest", "undated"])
    assert ids(select_education(EDUCATION, policy)) == ["newest", "undated"]


def test_most_recent_education():
    expected = ["ongoing", "newest", "tie-a", "tie-b", "undated"]
    shuffled = random.Random(1).sample(EDUCATION, len(EDUCATION))
    assert ids(select_education(shuffled, RecordSelection(mode="most_recent"))) == expected
    assert (
        ids(select_education(shuffled, RecordSelection(mode="most_recent", max_items=2)))
        == expected[:2]
    )


def test_most_recent_publications():
    publications = [pub("old", 2001), pub("b", 2020), pub("a", 2020), pub("new", 2024)]
    policy = RecordSelection(mode="most_recent", max_items=3)
    assert ids(select_publications(publications, policy)) == ["new", "a", "b"]


def test_disabled_section_selects_nothing():
    policy = RecordSelection(enabled=False, mode="explicit_ids", ids=["gone"])
    assert select_education(EDUCATION, policy) == []


def test_unknown_id(fails_with):
    with fails_with("UNKNOWN_RECORD_ID", "gone"):
        select_education(EDUCATION, RecordSelection(mode="explicit_ids", ids=["newest", "gone"]))


def test_repeated_id(fails_with):
    with fails_with("DUPLICATE_RECORD_ID", "newest"):
        select_education(EDUCATION, RecordSelection(mode="explicit_ids", ids=["newest", "newest"]))


@pytest.mark.parametrize("enabled", [True, False])
@pytest.mark.parametrize(
    "options",
    [
        {"ids": ["newest"]},
        {"mode": "most_recent", "ids": ["newest"]},
        {"mode": "explicit_ids"},
        {"max_items": 1},
        {"mode": "explicit_ids", "ids": ["newest"], "max_items": 1},
    ],
)
def test_invalid_option_combinations(fails_with, options, enabled):
    with fails_with("INVALID_POLICY"):
        select_education(EDUCATION, RecordSelection(enabled=enabled, **options))


def test_jobs_are_ordered_newest_first():
    jobs = [
        job("old", "2010-01", "2012-01"),
        job("same-end-later-start", "2014-01", "2015-01"),
        job("tie-b", "2013-01", "2015-01"),
        job("tie-a", "2013-01", "2015-01"),
        job("current-old", "2009-01"),
        job("current-new", "2020-01"),
    ]
    expected = ["current-new", "current-old", "same-end-later-start", "tie-a", "tie-b", "old"]
    assert ids(order_experiences(jobs)) == expected
    assert ids(order_experiences(jobs[::-1])) == expected
