"""Command line interface."""

import os
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Annotated, NamedTuple

import typer
from pydantic import ValidationError

from resume_tailor.assembly import check_configuration, years_of_experience
from resume_tailor.build import build_resume
from resume_tailor.domain.config import RunConfig
from resume_tailor.domain.content import GeneratedContent
from resume_tailor.domain.evidence import FitReport
from resume_tailor.domain.run import ErrorCode, ResumeTailorError, RunError
from resume_tailor.kb import load_kb
from resume_tailor.rendering.latex import Template, load_template
from resume_tailor.reports import render_fit_report
from resume_tailor.runs import Run, start_run
from resume_tailor.yaml_io import YamlFormatError, describe, parse_yaml

# Local variables in tracebacks could reveal personal data or the API key.
app = typer.Typer(no_args_is_help=True, pretty_exceptions_show_locals=False)

ConfigOption = Annotated[Path, typer.Option("--config", help="Run configuration.")]
OutputOption = Annotated[Path, typer.Option("--output", help="Parent folder for run results.")]
DEFAULT_CONFIG = Path("resume-tailor.yaml")
DEFAULT_OUTPUT = Path("output")
API_KEY_VARIABLE = "LITELLM_API_KEY"


class Setup(NamedTuple):
    config: RunConfig
    kb_path: Path
    template: Template


@app.callback()
def main() -> None:
    """Build resumes from your own career records."""


@app.command()
def render(
    content_file: Annotated[Path, typer.Argument(help="Content file, such as content.yaml.")],
    config: ConfigOption = DEFAULT_CONFIG,
    output: OutputOption = DEFAULT_OUTPUT,
) -> None:
    """Build a resume and review report from a content file, without an LLM."""
    setup = _check_setup(config)
    with _recorded_run(output) as run:
        snapshot = load_kb(setup.kb_path)
        run.record_metadata(snapshot, setup.template, model_id=None)
        content = _load_content(content_file)
        build_resume(run, content, snapshot, setup.config, setup.template, date.today())


JdArgument = Annotated[Path, typer.Argument(help="Job description as text, or - for stdin.")]


@app.command()
def fit(
    jd_file: JdArgument,
    config: ConfigOption = DEFAULT_CONFIG,
    output: OutputOption = DEFAULT_OUTPUT,
) -> None:
    """Report how well your records match a job description, without building a resume."""
    # Imported here and in `tailor` so that `render` never loads the LLM code.
    from resume_tailor.workflow import run_fit

    with _llm_run(config, output) as (run, setup, snapshot, client, monitor):
        run_fit(client, _load_job_description(jd_file), snapshot, setup.config, monitor)


@app.command()
def tailor(
    jd_file: JdArgument,
    config: ConfigOption = DEFAULT_CONFIG,
    output: OutputOption = DEFAULT_OUTPUT,
) -> None:
    """Build a resume for a job description, with a fit report and a review report."""
    from resume_tailor.workflow import run_tailor

    with _llm_run(config, output) as (run, setup, snapshot, client, monitor):
        check_configuration(snapshot, setup.config)
        today = date.today()
        run_tailor(
            client,
            _load_job_description(jd_file),
            snapshot,
            setup.config,
            monitor,
            years_of_experience(snapshot.profile.experiences, today),
            build=lambda content: build_resume(
                run, content, snapshot, setup.config, setup.template, today
            ),
        )


@contextmanager
def _llm_run(config: Path, output: Path) -> Iterator[tuple]:
    """Prepare what `fit` and `tailor` share: checks, run folder, records, client and monitor."""
    setup = _check_setup(config)
    api_key = _require_api_key()
    from resume_tailor.llm import client
    from resume_tailor.workflow import Monitor

    with _recorded_run(output) as run:
        snapshot = load_kb(setup.kb_path)
        run.record_metadata(snapshot, setup.template, model_id=setup.config.llm.model)

        def save_fit_report(report: FitReport) -> None:
            run.result.fit_report = report
            run.write("fit-report.md", render_fit_report(report, snapshot.profile))

        monitor = Monitor(
            progress=lambda message: typer.echo(message, err=True),
            save_fit_report=save_fit_report,
            stage_seconds=run.result.stage_seconds,
            warnings=run.result.warnings,
        )
        yield run, setup, snapshot, client.LiteLlmClient(setup.config.llm, api_key), monitor


@contextmanager
def _recorded_run(output: Path) -> Iterator[Run]:
    """Create the run folder, and always record how the run ended."""
    run = _start(output)
    try:
        yield run
    except ResumeTailorError as error:
        _finish(run, error)
    else:
        _finish(run)


def _require_api_key() -> str:
    key = os.environ.get(API_KEY_VARIABLE, "").strip()
    if not key:
        message = (
            f"{API_KEY_VARIABLE} is not set. Add it to .env and run the command with "
            "`uv run --env-file .env resume-tailor ...`"
        )
        _print_error(RunError(code=ErrorCode.MISSING_API_KEY, stage="setup", message=message))
        raise typer.Exit(1)
    return key


def _load_job_description(path: Path) -> str:
    try:
        data = typer.get_binary_stream("stdin").read() if str(path) == "-" else path.read_bytes()
        return data.decode("utf-8")
    except OSError as error:
        problem = f"cannot be read ({error.strerror})"
    except UnicodeDecodeError:
        problem = "is not UTF-8 text"
    raise ResumeTailorError(
        ErrorCode.INVALID_JOB_DESCRIPTION, "job description", f"{path} {problem}"
    )


def _check_setup(config_path: Path) -> Setup:
    """Check what a run needs before creating its folder."""
    try:
        config = _load_config(config_path)
        kb_path = config_path.parent / Path(config.knowledge_base.path).expanduser()
        if not kb_path.is_dir():
            raise ResumeTailorError(
                ErrorCode.KB_NOT_FOUND, "setup", f"knowledge_base.path is not a folder: {kb_path}"
            )
        template = load_template(config.rendering.template)
    except ResumeTailorError as error:
        _print_error(error.error)
        raise typer.Exit(1) from None
    return Setup(config, kb_path, template)


def _load_config(path: Path) -> RunConfig:
    def invalid(message: str, code: ErrorCode = ErrorCode.INVALID_CONFIG) -> ResumeTailorError:
        return ResumeTailorError(code, "setup", f"{path}: {message}")

    try:
        return RunConfig.model_validate(parse_yaml(path.read_bytes()))
    except OSError as error:
        raise invalid(f"cannot be read ({error.strerror})") from error
    except YamlFormatError as error:
        raise invalid(str(error)) from error
    except ValidationError as error:
        fields = {item["loc"][0] if item["loc"] else None for item in error.errors()}
        only_policies = fields <= {"sections", "section_order"}
        code = ErrorCode.INVALID_POLICY if only_policies else ErrorCode.INVALID_CONFIG
        raise invalid(describe(error), code) from error


def _load_content(path: Path) -> GeneratedContent:
    try:
        return GeneratedContent.model_validate(parse_yaml(path.read_bytes()))
    except OSError as error:
        problem = f"cannot be read ({error.strerror})"
    except YamlFormatError as error:
        problem = str(error)
    except ValidationError as error:
        problem = describe(error)
    raise ResumeTailorError(ErrorCode.INVALID_CONTENT_FILE, "content file", f"{path}: {problem}")


def _start(output: Path) -> Run:
    try:
        return start_run(output, datetime.now(UTC).astimezone())
    except OSError as error:
        raise typer.BadParameter(
            f"cannot create a run folder in {output} ({error.strerror})", param_hint="--output"
        ) from error


def _finish(run: Run, error: ResumeTailorError | None = None) -> None:
    result = run.finish(error)
    for path in run.files():
        typer.echo(path)
    for warning in result.warnings:
        typer.echo(f"Warning: {warning}", err=True)
    for item in result.errors:
        _print_error(item)
    if result.errors:
        raise typer.Exit(1)


def _print_error(error: RunError) -> None:
    records = f" [{', '.join(error.record_ids)}]" if error.record_ids else ""
    typer.echo(f"Error {error.code} during {error.stage}: {error.message}{records}", err=True)
