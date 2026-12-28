import pytest

from resume_tailor.domain.content import BulletPlan
from resume_tailor.domain.evidence import EvidenceMatch, JobRequirement
from resume_tailor.llm import client as module
from resume_tailor.llm.client import RequestFailedError
from resume_tailor.llm.stages import (
    build_fit_report,
    write_experience,
    write_headline,
    write_skills,
    write_summary,
)
from tests.fakes import FakeLlm


@pytest.fixture(autouse=True)
def no_waiting(monkeypatch):
    monkeypatch.setattr(module, "RETRY_WAIT_SECONDS", 0)


@pytest.fixture
def report():
    """Kafka is transferable for the queue work, Python only unverified, Japanese missing."""
    requirements = [
        JobRequirement(
            id=f"req-{n:02d}",
            description=text,
            category="must_have",
            priority=5,
            technologies=technologies,
            expected_depth="7+ years",
        )
        for n, (text, technologies) in enumerate(
            [("Message streaming", ["Kafka"]), ("python scripting", []), ("Japanese", [])], 1
        )
    ]

    def match(requirement_id, type):
        return EvidenceMatch(
            requirement_id=requirement_id,
            record_id="ach-acme-queue",
            evidence_type=type,
            relevance_score=0.9,
            rationale="x",
        )

    return build_fit_report(
        requirements, [match("req-01", "transferable"), match("req-02", "unverified")]
    )


def plan(kind="targeted", primary="ach-acme-queue", supporting=()):
    return BulletPlan(
        experience_id="exp-acme",
        kind=kind,
        primary_achievement_id=primary,
        supporting_achievement_ids=list(supporting),
    )


@pytest.fixture
def write(snapshot, report):
    def run(llm, *plans, job="exp-acme"):
        [experience] = [e for e in snapshot.profile.experiences if e.id == job]
        return write_experience(llm, experience, list(plans), report, snapshot.profile.achievements)

    return run


def sent(llm, stage) -> str:
    [request] = llm.sent_to(stage)
    return request.messages[1]["content"]


# --- Bullets ---


def test_targeted_bullet_sees_only_its_matched_requirements(write):
    llm = FakeLlm(title=[{"title": "Backend Engineer"}], bullet=[{"text": " Moved  updates\n"}])
    content, warnings = write(llm, plan())
    text = sent(llm, "bullet")
    assert "Message streaming" in text and "Kafka" in text and "transferable" in text
    assert "python scripting" not in text and "Japanese" not in text
    assert "RabbitMQ workers" in text and "order API" not in text
    [bullet] = content.bullets
    assert bullet.text == "Moved updates."
    assert (bullet.kind, bullet.primary_achievement_id) == ("targeted", "ach-acme-queue")
    assert content.displayed_title == "Backend Engineer" and warnings == []


def test_missing_result_is_stated(write):
    llm = FakeLlm(title=[{"title": "Backend Engineer"}], bullet=[{"text": "x"}])
    write(llm, plan(primary="ach-acme-oncall"))
    assert "result: not recorded" in sent(llm, "bullet")


def test_overall_bullet_sees_no_requirements(write):
    llm = FakeLlm(title=[{"title": "Backend Engineer"}], bullet=[{"text": "x"}])
    content, _ = write(llm, plan("overall", "ach-acme-orders", ["ach-acme-queue"]))
    text = sent(llm, "bullet")
    assert "<requirements>" not in text and "Kafka" not in text
    assert "order API" in text and "RabbitMQ" in text
    [bullet] = content.bullets
    assert bullet.kind == "overall"
    assert bullet.supporting_achievement_ids == ["ach-acme-queue"]


@pytest.mark.parametrize("bad", [" ", "Moved updates (ach-acme-queue)."])
def test_blank_text_and_visible_ids_are_rejected(write, bad):
    llm = FakeLlm(title=[{"title": "Backend Engineer"}], bullet=[{"text": bad}, {"text": "Good."}])
    assert write(llm, plan())[0].bullets[0].text == "Good."


# --- Titles ---


def test_title_must_be_allowed_and_falls_back(write):
    llm = FakeLlm(title=[{"title": "Principal Engineer"}] * 3, bullet=[{"text": "x"}])
    content, [warning] = write(llm, plan())
    assert content.displayed_title == "Software Engineer"
    assert "exp-acme" in warning and "Software Engineer" in warning
    assert "Japanese" in llm.sent_to("title")[0].messages[1]["content"]  # all requirements


def test_single_title_needs_no_call(write):
    llm = FakeLlm(bullet=[{"text": "x"}])
    content, _ = write(llm, plan("overall", "ach-cafe-team"), job="exp-cafe")
    assert content.displayed_title == "Shift Supervisor"


def test_unavailable_model_is_not_a_title_fallback(write, fails_with):
    with fails_with("LLM_REQUEST_FAILED"):
        write(FakeLlm(title=[RequestFailedError("down")] * 3), plan())


# --- Skills ---


def skills(llm, snapshot, report):
    groups = write_skills(llm, report, snapshot.profile.achievements)
    return {g.name: [s.name for s in g.skills] for g in groups}, groups


def test_recorded_skill_named_by_a_requirement_is_always_included(snapshot, report):
    """Python is only an unverified match, and the model leaves it out."""
    llm = FakeLlm(skills=[{"groups": [{"name": "Tools", "skills": ["Docker"]}]}])
    names, groups = skills(llm, snapshot, report)
    assert names == {"Tools": ["Docker", "Python"]}  # and never Kafka, which is not recorded
    assert groups[0].skills[0].achievement_ids == ["ach-acme-queue", "ach-globex-forecast"]


def test_required_skills_get_a_group_if_there_is_none(snapshot, report):
    names, _ = skills(FakeLlm(skills=[{"groups": []}]), snapshot, report)
    assert names == {"Skills": ["Python"]}


@pytest.mark.parametrize(
    "bad",
    [
        [{"name": "A", "skills": ["Kafka"]}],
        [{"name": "A", "skills": ["Docker", "Docker"]}],
        [{"name": "A", "skills": ["Docker"]}, {"name": "B", "skills": ["Docker"]}],
        [{"name": "", "skills": ["Docker"]}],
        [{"name": "A" * 41, "skills": ["Docker"]}],
        [{"name": "A", "skills": []}],
    ],
    ids=["not recorded", "repeated", "in two groups", "no name", "long name", "empty"],
)
def test_invalid_skill_groups_are_rejected(snapshot, report, fails_with, bad):
    with fails_with("LLM_OUTPUT_INVALID"):
        skills(FakeLlm(skills=[{"groups": bad}] * 3), snapshot, report)


def test_only_recorded_names_are_offered(snapshot, report):
    llm = FakeLlm(skills=[{"groups": []}])
    skills(llm, snapshot, report)
    offered = sent(llm, "skills").split("<skills>")[1]
    assert "- C#\n" in offered and "- Mentoring\n" in offered and "Kafka" not in offered
    assert "Japanese" in sent(llm, "skills")


@pytest.mark.parametrize(
    "description, technologies, expected",
    [
        ("C# services", [], ["C#"]),
        ("C++ and JavaScript", [], []),
        ("Any language", ["c"], ["C"]),
        ("Java-based services", [], ["Java"]),
    ],
)
def test_names_are_found_as_whole_words(snapshot, description, technologies, expected):
    record = snapshot.profile.achievements[0].model_copy(
        update={"technologies": ["C", "C#", "Java"], "competencies": []}
    )
    requirement = JobRequirement(
        id="r",
        description=description,
        category="must_have",
        priority=5,
        technologies=technologies,
    )
    llm = FakeLlm(skills=[{"groups": []}])
    groups = write_skills(llm, build_fit_report([requirement], []), [record])
    assert [s.name for g in groups for s in g.skills] == expected


def test_no_recorded_skills_needs_no_call(snapshot, report):
    bare = snapshot.profile.achievements[0].model_copy(
        update={"technologies": [], "competencies": []}
    )
    assert write_skills(FakeLlm(), report, [bare]) == []


# --- Summary and headline ---


def summary(llm, report, records):
    return write_summary(llm, report, records, ["Backend Engineer"], 7)


def headline(llm, report, records):
    return write_headline(llm, report, records, ["Backend Engineer"])


SUMMARY = {"text": "Builds services.", "achievement_ids": ["ach-acme-queue"]}
HEADLINE = {
    "title": "Backend Engineer",
    "areas": ["API design", "RabbitMQ"],
    "achievement_ids": ["ach-acme-queue"],
}


@pytest.mark.parametrize(
    "stage, write, good, text",
    [
        ("summary", summary, SUMMARY, "Builds services."),
        ("headline", headline, HEADLINE, "Backend Engineer focused on API design and RabbitMQ"),
    ],
)
def test_grounded_text(snapshot, report, fails_with, stage, write, good, text):
    records = snapshot.profile.achievements[:2]
    llm = FakeLlm(**{stage: [good]})
    result = write(llm, report, records)
    assert (result.text, result.achievement_ids) == (text, ["ach-acme-queue"])
    request = sent(llm, stage)
    for expected in ("Message streaming", "python scripting", "Japanese", "Backend Engineer"):
        assert expected in request
    assert "order API" in request and "RabbitMQ" in request and "retrieval" not in request
    assert ("7 in total" in request) == (stage == "summary")

    for ids in ([], ["ach-acme-assistant"], ["ach-acme-queue"] * 2):
        with fails_with("LLM_OUTPUT_INVALID"):
            write(FakeLlm(**{stage: [good | {"achievement_ids": ids}] * 3}), report, records)


@pytest.mark.parametrize(
    "bad", [{"title": "Principal Engineer"}, {"areas": []}, {"areas": ["x"] * 4}, {"areas": [" "]}]
)
def test_invalid_headline_parts_are_rejected(snapshot, report, fails_with, bad):
    with fails_with("LLM_OUTPUT_INVALID"):
        llm = FakeLlm(headline=[HEADLINE | bad] * 3)
        headline(llm, report, snapshot.profile.achievements)


def test_headline_uses_recorded_capitals(snapshot, report):
    llm = FakeLlm(headline=[HEADLINE | {"areas": ["api design", "rabbitmq", "data modeling"]}])
    text = headline(llm, report, snapshot.profile.achievements).text
    assert text == "Backend Engineer focused on API design, RabbitMQ and data modeling"


def test_writers_never_see_contact_details_or_requested_depth(write, snapshot, report):
    llm = FakeLlm(
        title=[{"title": "Backend Engineer"}],
        bullet=[{"text": "x"}],
        skills=[{"groups": []}],
        summary=[SUMMARY],
        headline=[HEADLINE],
    )
    write(llm, plan())
    records = snapshot.profile.achievements
    write_skills(llm, report, records)
    summary(llm, report, records)
    headline(llm, report, records)
    contact = snapshot.profile.contact.model_dump(exclude_none=True)
    for value in [*contact.values(), "7+ years"]:
        assert value not in llm.everything_sent
