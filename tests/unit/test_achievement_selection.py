import pytest

from resume_tailor.domain.config import BulletBudget
from resume_tailor.domain.evidence import EvidenceMatch, JobRequirement
from resume_tailor.domain.records import Achievement, Experience
from resume_tailor.llm.stages import build_fit_report
from resume_tailor.selection import select_achievements


def job(id: str) -> Experience:
    return Experience(
        id=id,
        employer=id,
        start_date="2020-01",
        official_title="Engineer",
        allowed_titles=["Engineer"],
    )


def achievements(**counts) -> list[Achievement]:
    """`achievements(a=2)` gives a1 and a2, both belonging to job a."""
    return [
        Achievement(id=f"{job}{n}", experience_id=job, context="c", action="a")
        for job, count in counts.items()
        for n in range(1, count + 1)
    ]


def select(records, matches, priorities=(5, 5, 5, 5), **budget):
    """Each match is (requirement number, achievement ID, score, optional type)."""
    requirements = [
        JobRequirement(id=f"r{n}", description="x", category="must_have", priority=priority)
        for n, priority in enumerate(priorities, 1)
    ]
    found = [
        EvidenceMatch(
            requirement_id=f"r{number}",
            record_id=id,
            relevance_score=score,
            evidence_type=type[0] if type else "direct",
            rationale="x",
        )
        for number, id, score, *type in matches
    ]
    jobs = [job(id) for id in dict.fromkeys(a.experience_id for a in records)]
    report = build_fit_report(requirements, found)
    return select_achievements(report, jobs, records, BulletBudget(**budget))


def chosen(plans) -> list[str]:
    return [p.primary_achievement_id for p in plans]


def test_every_job_gets_a_bullet():
    plans = select(achievements(a=2, b=2, c=1), [(1, "a2", 0.9), (2, "b1", 0.1)])
    assert [(p.experience_id, p.kind, p.primary_achievement_id) for p in plans] == [
        ("a", "targeted", "a2"),
        ("b", "targeted", "b1"),
        ("c", "overall", "c1"),
    ]
    assert all(p.supporting_achievement_ids == [] for p in plans)


def test_overall_bullet_cites_the_first_four_achievements():
    [plan] = select(achievements(a=6), [])
    assert plan.kind == "overall"
    assert (plan.primary_achievement_id, plan.supporting_achievement_ids) == (
        "a1",
        ["a2", "a3", "a4"],
    )


@pytest.mark.parametrize("match", [(1, "a1", 0.9, "unverified"), (1, "edu-x", 0.9)])
def test_unverified_and_education_matches_are_ignored(match):
    assert [p.kind for p in select(achievements(a=1), [match])] == ["overall"]


def test_an_achievement_that_adds_nothing_is_left_out():
    matches = [(1, "a1", 0.9), (1, "a2", 0.8), (2, "a3", 0.2)]
    assert chosen(select(achievements(a=3), matches)) == ["a1", "a3"]


def test_priority_and_evidence_type_weigh_the_score():
    records = achievements(a=3)
    # 5 * 0.5 = 2.5 direct; 5 * 0.8 * 0.6 = 2.4 transferable; 2 * 1.0 = 2.0 low priority
    matches = [(3, "a1", 1.0), (2, "a2", 0.8, "transferable"), (1, "a3", 0.5)]
    assert chosen(select(records, matches, priorities=(5, 5, 2))) == ["a3", "a2", "a1"]


def test_total_budget_goes_to_the_largest_gain():
    matches = [(1, "a1", 0.9), (2, "a2", 0.3), (3, "b1", 0.9), (4, "b2", 0.8)]
    assert chosen(select(achievements(a=2, b=2), matches, max_total=3)) == ["a1", "b1", "b2"]


def test_budget_per_job():
    matches = [(1, "a1", 0.9), (2, "a2", 0.8), (3, "a3", 0.7), (4, "b1", 0.1)]
    plans = select(achievements(a=3, b=1), matches, max_per_experience=2)
    assert chosen(plans) == ["a1", "a2", "b1"]


def test_budget_smaller_than_the_number_of_jobs(fails_with):
    with fails_with("BULLET_BUDGET_TOO_SMALL"):
        select(achievements(a=1, b=1), [], max_total=1)


def test_ties_follow_the_kb_order_and_results_repeat():
    matches = [(2, "a2", 0.7), (1, "a1", 0.7), (3, "a3", 0.7)]
    first = select(achievements(a=3), matches, max_total=2)
    assert chosen(first) == ["a1", "a2"]
    assert select(achievements(a=3), matches[::-1], max_total=2) == first
