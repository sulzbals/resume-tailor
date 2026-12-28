"""Every documented failure names its cause and the affected record or step (SC-009).

Each code is triggered here once, through the function that reports it. Other tests cover the
variants. A new code without a trigger fails `test_every_code_is_covered`.
"""

import re

import pytest
from typer.testing import CliRunner

from resume_tailor.assembly import assemble, load_static_data
from resume_tailor.cli import app
from resume_tailor.domain.config import RunConfig
from resume_tailor.domain.content import GeneratedContent
from resume_tailor.domain.document import ResumeDocument
from resume_tailor.domain.evidence import FitReport
from resume_tailor.domain.run import ErrorCode, ResumeTailorError
from resume_tailor.kb import load_kb
from resume_tailor.llm import client as llm
from resume_tailor.llm.stages import decompose
from resume_tailor.rendering import pdf
from resume_tailor.rendering.latex import render_latex
from resume_tailor.selection import select_achievements
from tests.conftest import EXAMPLES, ROOT
from tests.fakes import FakeLlm


class Failures:
    """One way to cause each error. A method returns what the user is shown."""

    def __init__(self, tmp_path, monkeypatch, kb_dir, edit_yaml, content_data, template):
        self.path = tmp_path
        self.monkeypatch = monkeypatch
        self.kb = kb_dir
        self.edit = edit_yaml
        self.content = content_data
        self.template = template
        self.config = tmp_path / "resume-tailor.yaml"
        self.config.write_bytes((EXAMPLES / "resume-tailor.yaml").read_bytes())
        edit_yaml(self.config, lambda d: d["knowledge_base"].update(path=str(kb_dir)))

    def command(self, name: str, file: str) -> str:
        args = [name, self.path / file, "--config", self.config, "--output", self.path / "out"]
        outcome = CliRunner().invoke(app, [str(a) for a in args])
        assert outcome.exit_code == 1, outcome.output
        [line] = [x for x in outcome.stderr.splitlines() if x.startswith("Error ")]
        return line

    def load(self, file: str, change) -> None:
        self.edit(self.kb / file, change)
        load_kb(self.kb)

    def assemble(self, change_content=None, change_config=None) -> ResumeDocument:
        if change_content:
            change_content(self.content)
        config = RunConfig.model_validate(
            {"knowledge_base": {"path": "x"}, "rendering": {"template": "classic"}}
            | (change_config or {})
        )
        snapshot = load_kb(self.kb)
        document, _ = assemble(
            GeneratedContent.model_validate(self.content),
            load_static_data(snapshot, config.sections),
            snapshot.profile.achievements,
            config,
            self.template,
        )
        return document

    # Setup
    def invalid_config(self):
        self.edit(self.config, lambda d: d.update(colour="red"))
        return self.command("render", "content.yaml")

    def kb_not_found(self):
        self.edit(self.config, lambda d: d["knowledge_base"].update(path="nowhere"))
        return self.command("render", "content.yaml")

    def missing_api_key(self):
        self.monkeypatch.delenv("LITELLM_API_KEY", raising=False)
        return self.command("tailor", "job.txt")

    # Input and knowledge base
    def invalid_job_description(self):
        self.monkeypatch.setenv("LITELLM_API_KEY", "unused")
        return self.command("fit", "no-job.txt")

    def invalid_content_file(self):
        return self.command("render", "no-content.yaml")

    def invalid_policy(self):
        self.assemble(change_config={"sections": {"education": {"max_items": 1}}})

    def incompatible_schema(self):
        self.load("kb.yaml", lambda d: d.update(schema_version="9"))

    def invalid_record(self):
        self.load("experiences/01-acme.yaml", lambda d: d.update(start_date="March"))

    def missing_required_contact(self):
        self.load("contact.yaml", lambda d: d.pop("email"))

    def duplicate_record_id(self):
        self.load("education.yaml", lambda d: d.append(d[0]))

    def unknown_record_id(self):
        education = {"mode": "explicit_ids", "ids": ["edu-gone"]}
        self.assemble(change_config={"sections": {"education": education}})

    def experience_without_achievements(self):
        self.load("experiences/01-acme.yaml", lambda d: d.update(achievements=[]))

    def unsupported_template_section(self):
        self.template.manifest.sections.remove("skills")
        self.assemble()

    # Model
    def llm_request_failed(self):
        down = llm.RequestFailedError("HTTP 401: check LITELLM_API_KEY", temporary=False)
        decompose(FakeLlm(decomposition=[down]), "A job")

    def llm_output_invalid(self):
        decompose(FakeLlm(decomposition=["not JSON"] * llm.MAX_ATTEMPTS), "A job")

    # Selection and assembly
    def bullet_budget_too_small(self):
        config = RunConfig.model_validate(
            {
                "knowledge_base": {"path": "x"},
                "rendering": {"template": "classic"},
                "bullets": {"max_total": 1},
            }
        )
        profile = load_kb(self.kb).profile
        report = FitReport(requirements=[], matches=[], coverage=[])
        select_achievements(report, profile.experiences, profile.achievements, config.bullets)

    def missing_generated_section(self):
        self.assemble(lambda d: d["experiences"].pop(0))

    def unselected_record_included(self):
        self.assemble(lambda d: d["experiences"][0].update(experience_id="exp-gone"))

    def invalid_display_title(self):
        self.assemble(lambda d: d["experiences"][0].update(displayed_title="King"))

    def invalid_evidence_reference(self):
        self.assemble(lambda d: d["summary"].update(achievement_ids=["ach-gone"]))

    def unsupported_skill(self):
        self.assemble(lambda d: d["skill_groups"][0]["skills"][0].update(name="Falconry"))

    # Rendering and compilation
    def render_failed(self):
        self.template.source = r"\VAR{ document.nothing }"
        render_latex(self.assemble(), self.template)

    def compilation_failed(self):
        self.monkeypatch.setenv("PATH", "")
        pdf.compile_pdf(self.path / "resume.tex")

    def layout_constraint_violation(self):
        pdf.check_page_limit(3, 1)


# What the message must name: the cause, and the record, file or setting to fix.
EXPECTED = {
    "INVALID_CONFIG": ["resume-tailor.yaml", "colour"],
    "KB_NOT_FOUND": ["knowledge_base.path", "nowhere"],
    "MISSING_API_KEY": ["LITELLM_API_KEY", ".env"],
    "INVALID_JOB_DESCRIPTION": ["no-job.txt", "cannot be read"],
    "INVALID_CONTENT_FILE": ["no-content.yaml", "cannot be read"],
    "INVALID_POLICY": ["sections.education", "max_items"],
    "INCOMPATIBLE_SCHEMA": ["kb.yaml", "schema_version", "9"],
    "INVALID_RECORD": ["01-acme.yaml", "start_date", "exp-acme"],
    "MISSING_REQUIRED_CONTACT": ["contact.yaml", "email"],
    "DUPLICATE_RECORD_ID": ["education", "edu-"],
    "UNKNOWN_RECORD_ID": ["sections.education.ids", "edu-gone"],
    "EXPERIENCE_WITHOUT_ACHIEVEMENTS": ["achievement", "exp-acme"],
    "UNSUPPORTED_TEMPLATE_SECTION": ["classic", "skills"],
    "LLM_REQUEST_FAILED": ["decomposition", "HTTP 401", "LITELLM_API_KEY"],
    "LLM_OUTPUT_INVALID": ["decomposition", "3 attempts", "JSON"],
    "BULLET_BUDGET_TOO_SMALL": ["bullets.max_total", "4"],
    "MISSING_GENERATED_SECTION": ["no text", "exp-acme"],
    "UNSELECTED_RECORD_INCLUDED": ["knowledge base", "exp-gone"],
    "INVALID_DISPLAY_TITLE": ["displayed_title", "allowed_titles", "exp-acme"],
    "INVALID_EVIDENCE_REFERENCE": ["knowledge base", "ach-gone"],
    "UNSUPPORTED_SKILL": ["Falconry", "ach-"],
    "RENDER_FAILED": ["LaTeX", "nothing"],
    "COMPILATION_FAILED": ["Tectonic is not installed"],
    "LAYOUT_CONSTRAINT_VIOLATION": ["3 pages", "limit is 1", "rendering.max_pages"],
}


def test_every_code_is_covered():
    assert set(EXPECTED) == set(ErrorCode)


def test_every_code_is_documented():
    contracts = (ROOT / "docs" / "stage-contracts.md").read_text("utf-8")
    assert [code for code in ErrorCode if f"`{code}`" not in contracts] == []


@pytest.mark.parametrize("code", list(ErrorCode))
def test_message_names_the_cause(
    code, tmp_path, monkeypatch, kb_dir, edit_yaml, content_data, template
):
    failures = Failures(tmp_path, monkeypatch, kb_dir, edit_yaml, content_data, template)
    try:
        shown = getattr(failures, code.lower())()
    except ResumeTailorError as caught:
        error = caught.error
        assert error.code == code
        shown = f"Error {error.code} during {error.stage}: {error.message} {error.record_ids}"
    assert shown, "nothing failed"
    assert re.match(rf"Error {code} during [a-z ]+: \S", shown), shown
    for part in EXPECTED[code]:
        assert part in shown, shown
