import re

import pytest
import yaml
from pydantic import ValidationError

from resume_tailor.domain.config import RunConfig, SectionName
from resume_tailor.domain.content import GeneratedContent, SkillGroup
from resume_tailor.domain.evidence import EvidenceMatch, JobRequirement
from resume_tailor.domain.records import Education, Experience
from resume_tailor.domain.run import ErrorCode, ResumeTailorError
from tests.conftest import EXAMPLES, ROOT


def yaml_block(path: str, containing: str = "") -> dict:
    blocks = re.findall(r"```yaml\n(.*?)```", (ROOT / path).read_text("utf-8"), re.S)
    return yaml.safe_load(next(b for b in blocks if containing in b))


@pytest.mark.parametrize("path", ["README.md", "docs/domain-model.md"])
def test_documented_configuration_is_valid(path):
    config = RunConfig.model_validate(yaml_block(path))
    assert config.rendering.max_pages == 1
    assert config.section_order == list(SectionName)
    assert not config.sections.publications.enabled


def test_documented_content_file_is_valid():
    GeneratedContent.model_validate(
        yaml_block("specs/001-tailor-resume/contracts/cli.md", "headline")
    )


@pytest.mark.parametrize("name", ["resume-tailor.yaml", "resume-tailor-50.yaml"])
def test_example_configurations_are_valid(name):
    RunConfig.model_validate(yaml.safe_load((EXAMPLES / name).read_text("utf-8")))


def base_config(**changes) -> dict:
    return {"knowledge_base": {"path": "kb"}, "rendering": {"template": "classic"}} | changes


@pytest.mark.parametrize(
    "changes",
    [
        {"unknown": 1},
        {"language": "pt"},
        {"rendering": {"template": "classic", "max_pages": 3}},
        {"rendering": {"template": "classic", "max_pages": 0}},
        {"knowledge_base": {"type": "database", "path": "kb"}},
        {"bullets": {"max_total": 0}},
        {"bullets": {"max_per_experience": 0}},
        {"llm": {"max_concurrency": 0}},
        {"llm": {"timeout_seconds": 0}},
        {"llm": {"api_key": "secret"}},
        {"sections": {"experiences": {"enabled": False}}},
        {"sections": {"education": {"mode": "newest"}}},
        {"sections": {"education": {"max_items": 0}}},
        {"section_order": ["hobbies"]},
    ],
)
def test_invalid_configuration_is_rejected(changes):
    RunConfig.model_validate(base_config())
    with pytest.raises(ValidationError):
        RunConfig.model_validate(base_config(**changes))


@pytest.mark.parametrize("date", ["2020", "2020-13", "2020-1", "2020-01-01", ""])
def test_invalid_dates_are_rejected(date):
    with pytest.raises(ValidationError):
        Education(id="e", institution="i", degree="d", end_date=date)


def test_experience_needs_an_allowed_title():
    with pytest.raises(ValidationError):
        Experience(
            id="e", employer="x", start_date="2020-01", official_title="t", allowed_titles=[]
        )


@pytest.mark.parametrize("change", [{"priority": 0}, {"priority": 6}, {"category": "other"}])
def test_invalid_requirement_is_rejected(change):
    valid = {"id": "r", "description": "d", "category": "must_have", "priority": 5}
    JobRequirement.model_validate(valid)
    with pytest.raises(ValidationError):
        JobRequirement.model_validate(valid | change)


@pytest.mark.parametrize("change", [{"relevance_score": 1.1}, {"evidence_type": "missing"}])
def test_invalid_match_is_rejected(change):
    valid = {
        "requirement_id": "r",
        "achievement_id": "a",
        "evidence_type": "direct",
        "relevance_score": 1,
        "rationale": "x",
    }
    EvidenceMatch.model_validate(valid)
    with pytest.raises(ValidationError):
        EvidenceMatch.model_validate(valid | change)


def test_content_needs_citations_bullets_and_skills(content_data):
    GeneratedContent.model_validate(content_data)
    for broken in (
        content_data | {"headline": {"text": "x", "achievement_ids": []}},
        content_data
        | {"experiences": [{"experience_id": "e", "displayed_title": "t", "bullets": []}]},
    ):
        with pytest.raises(ValidationError):
            GeneratedContent.model_validate(broken)
    with pytest.raises(ValidationError):
        SkillGroup(name="Empty", skills=[])


def test_error_carries_its_structured_form():
    error = ResumeTailorError(ErrorCode.INVALID_RECORD, "kb loading", "bad", ["x"]).error
    assert (error.code, error.stage, error.record_ids) == ("INVALID_RECORD", "kb loading", ["x"])
