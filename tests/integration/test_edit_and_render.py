import difflib

import pytest
from typer.testing import CliRunner

from resume_tailor.cli import app
from tests.conftest import EXAMPLES
from tests.integration.test_tailor_command import Tailor

pytestmark = pytest.mark.tectonic


def test_only_the_edited_bullet_changes(tmp_path, monkeypatch, edit_yaml):
    monkeypatch.setenv("LITELLM_API_KEY", "sk-very-secret")
    tailor = Tailor(tmp_path, monkeypatch)
    assert tailor.run().exit_code == 0
    first = tailor.folder
    requests = len(tailor.llm.requests)

    def change(data):
        data["experiences"][0]["bullets"][1]["text"] = "Reworded by hand."

    edit_yaml(first / "content.yaml", change)
    monkeypatch.delenv("LITELLM_API_KEY")
    second = tmp_path / "second"
    args = ["render", first / "content.yaml", "--config", EXAMPLES / "resume-tailor.yaml"]
    outcome = CliRunner().invoke(app, [str(a) for a in [*args, "--output", second]])
    assert outcome.exit_code == 0, outcome.stderr
    assert len(tailor.llm.requests) == requests

    [rebuilt] = second.iterdir()
    before, after = [(f / "resume.tex").read_text("utf-8") for f in (first, rebuilt)]
    lines = difflib.ndiff(before.splitlines(), after.splitlines())
    changed = [line for line in lines if line[0] in "+-"]
    assert len(changed) == 2
    assert "Did the work." in changed[0] and "Reworded by hand." in changed[1]
    assert "Reworded by hand." in (rebuilt / "review.md").read_text("utf-8")
