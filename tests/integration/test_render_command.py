import shutil
import socket
from pathlib import Path

import pytest
import yaml
from pypdf import PdfReader
from typer.testing import CliRunner

from resume_tailor.cli import app
from resume_tailor.domain.run import RunResult
from tests.conftest import EXAMPLES

pytestmark = pytest.mark.tectonic
FILES = {"run.json", "content.yaml", "review.md", "resume.tex", "resume.pdf", "compile.log"}


class Workspace:
    """A writable copy of the examples, with a helper that runs the command."""

    def __init__(self, path: Path):
        self.config = path / "resume-tailor.yaml"
        self.content = path / "content.yaml"
        self.kb = path / "knowledge-base"
        self.output = path / "output"

    def render(self):
        args = ["render", self.content, "--config", self.config, "--output", self.output]
        outcome = CliRunner().invoke(app, [str(a) for a in args])
        if outcome.exception and not isinstance(outcome.exception, SystemExit):
            raise outcome.exception
        return outcome

    @property
    def runs(self) -> list[Path]:
        return sorted(self.output.iterdir()) if self.output.exists() else []

    @property
    def result(self) -> RunResult:
        return RunResult.model_validate_json((self.runs[-1] / "run.json").read_text("utf-8"))


@pytest.fixture
def space(tmp_path, monkeypatch) -> Workspace:
    def refuse(*args):
        raise AssertionError("render must not use the network")

    monkeypatch.setattr(socket.socket, "connect", refuse)
    monkeypatch.delenv("LITELLM_API_KEY", raising=False)
    return Workspace(Path(shutil.copytree(EXAMPLES, tmp_path / "examples")))


def test_example_renders(space, snapshot):
    outcome = space.render()
    assert outcome.exit_code == 0, outcome.stderr
    [run] = space.runs
    assert {p.name for p in run.iterdir()} == FILES
    assert all(str(run / name) in outcome.stdout for name in FILES)

    result = space.result
    assert (result.status, result.page_count, result.errors, result.warnings) == (
        "succeeded",
        1,
        [],
        [],
    )
    assert result.metadata.kb_snapshot_id == snapshot.snapshot_id
    assert result.metadata.model_id is None

    text = " ".join(PdfReader(run / "resume.pdf").pages[0].extract_text().split())
    for job in snapshot.profile.experiences:
        assert job.employer in text and job.location in text
    for fact in (
        "Mar 2021 – Present",
        "Sep 2018 – Feb 2021",
        "Aug 2016 – Aug 2018",
        "Sep 2014 – Jul 2016",
    ):
        assert fact in text
    assert "Computer Science" in text
    assert "Artificial Intelligence" not in text and "Queues" not in text


def test_repeated_runs_give_identical_latex(space):
    space.render()
    space.render()
    first, second = space.runs
    assert (first / "resume.tex").read_bytes() == (second / "resume.tex").read_bytes()


def test_saved_content_renders_again(space):
    space.render()
    space.content = space.runs[0] / "content.yaml"
    assert space.render().exit_code == 0
    first, second = space.runs
    assert (first / "resume.tex").read_bytes() == (second / "resume.tex").read_bytes()


def test_unknown_achievement(space):
    text = space.content.read_text("utf-8")
    old = "primary_achievement_id: ach-acme-queue"
    space.content.write_text(text.replace(old, "primary_achievement_id: ach-unknown"), "utf-8")
    outcome = space.render()
    assert outcome.exit_code == 1
    assert "INVALID_EVIDENCE_REFERENCE" in outcome.stderr and "ach-unknown" in outcome.stderr
    assert space.result.status == "failed"
    assert {p.name for p in space.runs[0].iterdir()} == {"run.json", "content.yaml"}


def test_unsupported_number_is_a_warning(space, edit_yaml):
    def change(data):
        data["experiences"][0]["bullets"][0]["text"] += " Improved by 77%."

    edit_yaml(space.content, change)
    outcome = space.render()
    assert outcome.exit_code == 0
    assert "exp-acme" in outcome.stderr and "77" in outcome.stderr
    assert len(space.result.warnings) == 1
    assert "77 does not appear" in (space.runs[0] / "review.md").read_text("utf-8")


def test_page_overflow_still_returns_the_pdf(space, edit_yaml):
    def change(data):
        data["experiences"][0]["bullets"] *= 12

    edit_yaml(space.content, change)
    outcome = space.render()
    assert outcome.exit_code == 1
    assert "LAYOUT_CONSTRAINT_VIOLATION" in outcome.stderr
    assert {p.name for p in space.runs[0].iterdir()} == FILES
    result = space.result
    assert result.status == "failed" and result.page_count > 1 and result.pdf_path


def test_compilation_failure_keeps_review_and_latex(space, edit_yaml):
    edit_yaml(space.content, lambda d: d["headline"].update(text="Rocket 🚀"))
    outcome = space.render()
    assert outcome.exit_code == 1 and "COMPILATION_FAILED" in outcome.stderr
    assert {p.name for p in space.runs[0].iterdir()} == FILES - {"resume.pdf"}
    assert space.result.pdf_path is None


@pytest.mark.parametrize("text", [None, "a: [", "- 1", "headline: x", ""])
def test_malformed_content_file(space, text):
    if text is None:
        space.content.unlink()
    else:
        space.content.write_text(text)
    outcome = space.render()
    assert outcome.exit_code == 1 and "INVALID_CONTENT_FILE" in outcome.stderr


def test_changed_kb_is_a_warning(space, edit_yaml):
    edit_yaml(space.content, lambda d: d.update(kb_snapshot_id="old"))
    outcome = space.render()
    assert outcome.exit_code == 0
    assert "career data has changed" in outcome.stderr


def test_invalid_kb_is_reported(space):
    (space.kb / "contact.yaml").unlink()
    outcome = space.render()
    assert outcome.exit_code == 1 and "MISSING_REQUIRED_CONTACT" in outcome.stderr
    assert space.result.metadata is None


@pytest.mark.parametrize(
    "change, code",
    [
        (None, "INVALID_CONFIG"),
        (lambda d: d.update(extra=1), "INVALID_CONFIG"),
        (lambda d: d["rendering"].update(template="fancy"), "INVALID_CONFIG"),
        (lambda d: d["sections"]["education"].update(mode="newest"), "INVALID_POLICY"),
        (lambda d: d["knowledge_base"].update(path="nowhere"), "KB_NOT_FOUND"),
    ],
)
def test_setup_failures_create_no_run_folder(space, edit_yaml, change, code):
    if change is None:
        space.config.unlink()
    else:
        edit_yaml(space.config, change)
    outcome = space.render()
    assert outcome.exit_code == 1 and code in outcome.stderr
    assert not space.output.exists()


@pytest.mark.parametrize("text", ["a: [", "", "- 1"])
def test_unreadable_configuration(space, text):
    space.config.write_text(text)
    outcome = space.render()
    assert outcome.exit_code == 1 and "INVALID_CONFIG" in outcome.stderr


def test_wrong_usage():
    assert CliRunner().invoke(app, ["render"]).exit_code == 2


def test_example_config_is_untouched(space):
    before = yaml.safe_load(space.config.read_text("utf-8"))
    space.render()
    assert yaml.safe_load(space.config.read_text("utf-8")) == before
