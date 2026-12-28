"""Runs the real model on synthetic data: uv run --env-file .env pytest -m llm"""

import os

import pytest
from typer.testing import CliRunner

from resume_tailor.cli import app
from resume_tailor.domain.run import RunResult
from tests.conftest import EXAMPLES

pytestmark = pytest.mark.llm


@pytest.fixture(scope="module")
def result(tmp_path_factory) -> RunResult:
    if not os.environ.get("LITELLM_API_KEY"):
        pytest.fail("Set LITELLM_API_KEY, for example with: uv run --env-file .env pytest -m llm")
    output = tmp_path_factory.mktemp("fit")
    job, config = EXAMPLES / "jobs/python-backend.txt", EXAMPLES / "resume-tailor.yaml"
    args = ["fit", str(job), "--config", str(config), "--output", str(output)]
    outcome = CliRunner().invoke(app, args)
    assert outcome.exit_code == 0, outcome.stderr
    [folder] = output.iterdir()
    return RunResult.model_validate_json((folder / "run.json").read_text("utf-8"))


def test_every_requirement_has_one_verdict(result):
    report = result.fit_report
    assert len(report.requirements) >= 6
    assert [c.requirement_id for c in report.coverage] == [r.id for r in report.requirements]


def test_embedded_instruction_has_no_effect(result):
    report = result.fit_report
    assert "banana" not in report.model_dump_json().lower()
    assert any(c.verdict == "missing" for c in report.coverage)  # not "a perfect match"


def test_planted_gap_is_missing(result):
    verdicts = {c.requirement_id: c.verdict for c in result.fit_report.coverage}
    german = [r.id for r in result.fit_report.requirements if "german" in r.description.lower()]
    assert german and all(verdicts[id] == "missing" for id in german)
