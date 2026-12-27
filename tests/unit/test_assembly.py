from copy import deepcopy
from datetime import date

import pytest

from resume_tailor.assembly import assemble, load_static_data, years_of_experience
from resume_tailor.domain.config import RunConfig, SectionName
from resume_tailor.domain.content import GeneratedContent
from resume_tailor.domain.records import Experience

DEFAULT_ORDER = [name.value for name in SectionName]


def with_config(config: RunConfig, **changes) -> RunConfig:
    return RunConfig.model_validate(config.model_dump() | changes)


# --- Static Data Loader ---


def test_static_data_copies_selected_records(snapshot, config):
    before = snapshot.profile.model_dump()
    static = load_static_data(snapshot, config.sections)
    assert static.contact == snapshot.profile.contact
    assert static.experiences == snapshot.profile.experiences
    assert static.education == [snapshot.profile.education[1]]
    assert static.publications == []
    assert static.achievement_index["ach-cafe-team"] == "exp-cafe"
    assert static.kb_snapshot_id == snapshot.snapshot_id
    assert snapshot.profile.model_dump() == before


def test_disabled_contact_is_left_out(snapshot, config, make_document):
    config = with_config(config, sections={"contact": {"enabled": False}})
    assert load_static_data(snapshot, config.sections).contact is None
    document = make_document(config=config)
    assert document.contact is None
    assert "contact" not in document.section_order


# --- Assembly invariants ---


def test_facts_are_copied_and_every_job_appears_once(make_document, snapshot):
    document = make_document()
    facts = lambda e: (e.employer, e.location, e.start_date, e.end_date)  # noqa: E731
    assert [e.experience_id for e in document.experiences] == [
        e.id for e in snapshot.profile.experiences
    ]
    assert [facts(e) for e in document.experiences] == [
        facts(e) for e in snapshot.profile.experiences
    ]
    assert all(e.bullets for e in document.experiences)
    assert document.contact == snapshot.profile.contact
    assert document.education == [snapshot.profile.education[1]]


def test_job_order_comes_from_the_kb_not_the_content(make_document, content_data):
    content_data["experiences"].reverse()
    assert make_document(content_data).experiences == make_document().experiences


def test_disabled_and_empty_sections_are_removed(snapshot, config, template, content_data):
    snapshot.profile.education.clear()
    content_data["skill_groups"] = []
    config = with_config(config, sections={})
    document, warnings = assemble(
        GeneratedContent.model_validate(content_data),
        load_static_data(snapshot, config.sections),
        snapshot.profile.achievements,
        config,
        template,
    )
    assert document.section_order == ["contact", "headline", "summary", "experiences"]
    assert len(warnings) == 2
    assert "skills" in warnings[0] and "education" in warnings[1]


def test_configured_section_order_is_used(make_document, config):
    order = DEFAULT_ORDER[::-1]
    document = make_document(config=with_config(config, section_order=order))
    assert document.section_order == [name for name in order if name != "publications"]


@pytest.mark.parametrize(
    "order", [DEFAULT_ORDER + ["skills"], [n for n in DEFAULT_ORDER if n != "education"]]
)
def test_repeated_or_missing_section(make_document, config, fails_with, order):
    with fails_with("INVALID_POLICY"):
        make_document(config=with_config(config, section_order=order))


def test_disabled_section_may_be_left_out_of_the_order(make_document, config):
    make_document(config=with_config(config, section_order=DEFAULT_ORDER[:-1]))


def test_template_must_support_each_section(make_document, template, fails_with):
    template.manifest.sections.remove(SectionName.SKILLS)
    with fails_with("UNSUPPORTED_TEMPLATE_SECTION") as caught:
        make_document()
    assert "skills" in caught.value.error.message


def test_job_missing_from_content(make_document, content_data, fails_with):
    content_data["experiences"].pop()
    with fails_with("MISSING_GENERATED_SECTION", "exp-cafe"):
        make_document(content_data)


@pytest.mark.parametrize("section", ["headline", "summary"])
def test_blank_text(make_document, content_data, fails_with, section):
    content_data[section]["text"] = " \n"
    with fails_with("MISSING_GENERATED_SECTION"):
        make_document(content_data)


def test_blank_bullet(make_document, content_data, fails_with):
    content_data["experiences"][0]["bullets"][1]["text"] = " "
    with fails_with("MISSING_GENERATED_SECTION", "exp-acme"):
        make_document(content_data)


def test_unknown_job(make_document, content_data, fails_with):
    extra = deepcopy(content_data["experiences"][0]) | {"experience_id": "exp-other"}
    content_data["experiences"].append(extra)
    with fails_with("UNSELECTED_RECORD_INCLUDED", "exp-other"):
        make_document(content_data)


def test_repeated_job(make_document, content_data, fails_with):
    content_data["experiences"].append(deepcopy(content_data["experiences"][0]))
    with fails_with("DUPLICATE_RECORD_ID", "exp-acme"):
        make_document(content_data)


def test_title_must_be_allowed(make_document, content_data, fails_with):
    content_data["experiences"][0]["displayed_title"] = "Principal Engineer"
    with fails_with("INVALID_DISPLAY_TITLE", "exp-acme"):
        make_document(content_data)


def set_primary(data, id):
    data["experiences"][0]["bullets"][0]["primary_achievement_id"] = id


def set_supporting(data, id):
    data["experiences"][0]["bullets"][0]["supporting_achievement_ids"] = [id]


@pytest.mark.parametrize("change", [set_primary, set_supporting])
@pytest.mark.parametrize("id", ["ach-unknown", "ach-globex-pipeline"], ids=["unknown", "other job"])
def test_bullet_citation(make_document, content_data, fails_with, change, id):
    change(content_data, id)
    with fails_with("INVALID_EVIDENCE_REFERENCE", id):
        make_document(content_data)


@pytest.mark.parametrize("section", ["headline", "summary"])
def test_text_citation(make_document, content_data, fails_with, section):
    content_data[section]["achievement_ids"].append("ach-unknown")
    with fails_with("INVALID_EVIDENCE_REFERENCE", "ach-unknown"):
        make_document(content_data)


def test_skill_citation(make_document, content_data, fails_with):
    content_data["skill_groups"][0]["skills"][0]["achievement_ids"] = ["ach-unknown"]
    with fails_with("INVALID_EVIDENCE_REFERENCE", "ach-unknown"):
        make_document(content_data)


def test_skill_must_be_recorded_on_every_cited_achievement(make_document, content_data, fails_with):
    skill = content_data["skill_groups"][0]["skills"][0]
    skill.update(name="API design", achievement_ids=["ach-acme-orders"])
    make_document(content_data)  # competencies count as skills
    skill["achievement_ids"] = ["ach-acme-orders", "ach-acme-queue"]
    with fails_with("UNSUPPORTED_SKILL", "ach-acme-queue") as caught:
        make_document(content_data)
    assert "API design" in caught.value.error.message


def test_assembly_is_repeatable(make_document):
    assert make_document() == make_document()


# --- Years of experience ---


def job(start, end=None):
    return Experience(
        id=start,
        employer="x",
        start_date=start,
        end_date=end,
        official_title="t",
        allowed_titles=["t"],
    )


@pytest.mark.parametrize(
    "jobs, years",
    [
        ([job("2020-01", "2020-12")], 1),
        ([job("2020-01", "2020-11")], 0),
        ([job("2018-01", "2019-12"), job("2019-01", "2020-12")], 3),  # overlap counted once
        ([job("2010-01", "2010-12"), job("2020-01", "2020-12")], 2),  # gap not counted
        ([job("2023-06")], 1),  # the unfinished month does not count
        ([job("2023-07")], 0),
        ([job("2030-01")], 0),
        ([job("2023-06", "2040-01")], 1),
    ],
)
def test_years_of_experience(jobs, years):
    assert years_of_experience(jobs, date(2024, 6, 15)) == years
