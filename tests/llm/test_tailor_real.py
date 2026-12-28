"""Runs the real model on synthetic data: uv run --env-file .env pytest -m llm"""

import os

import pytest
from typer.testing import CliRunner

from resume_tailor.cli import app
from resume_tailor.domain.run import RunResult
from tests.conftest import EXAMPLES

pytestmark = [pytest.mark.llm, pytest.mark.tectonic]


@pytest.fixture(scope="module")
def folder(tmp_path_factory):
    if not os.environ.get("LITELLM_API_KEY"):
        pytest.fail("Set LITELLM_API_KEY, for example with: uv run --env-file .env pytest -m llm")
    output = tmp_path_factory.mktemp("tailor")
    job, config = EXAMPLES / "jobs/multi-agent-ai.txt", EXAMPLES / "resume-tailor.yaml"
    args = ["tailor", str(job), "--config", str(config), "--output", str(output)]
    outcome = CliRunner().invoke(app, args)
    assert outcome.exit_code == 0, outcome.stderr
    [folder] = output.iterdir()
    return folder


def test_all_files_are_written(folder):
    assert {p.name for p in folder.iterdir()} == {
        "run.json",
        "fit-report.md",
        "content.yaml",
        "review.md",
        "resume.tex",
        "resume.pdf",
        "compile.log",
    }


def test_every_text_cites_existing_achievements(folder, snapshot):
    """Assembly checks this too; here it is checked against the saved result."""
    document = RunResult.model_validate_json((folder / "run.json").read_text("utf-8")).document
    jobs = {a.id: a.experience_id for a in snapshot.profile.achievements}
    recorded = {a.id: {*a.technologies, *a.competencies} for a in snapshot.profile.achievements}
    assert {e.experience_id for e in document.experiences} == set(jobs.values())
    for job in document.experiences:
        for bullet in job.bullets:
            for id in [bullet.primary_achievement_id, *bullet.supporting_achievement_ids]:
                assert jobs[id] == job.experience_id
    for text in (document.headline, document.summary):
        assert text.achievement_ids and set(text.achievement_ids) <= set(jobs)
    skills = [skill for group in document.skill_groups for skill in group.skills]
    assert skills
    assert all(skill.name in recorded[id] for skill in skills for id in skill.achievement_ids)
