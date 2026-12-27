"""Command line interface."""

from datetime import UTC, date, datetime
from pathlib import Path
from typing import Annotated, NamedTuple

import typer
from pydantic import ValidationError

from resume_tailor.build import build_resume
from resume_tailor.domain.config import RunConfig
from resume_tailor.domain.content import GeneratedContent
from resume_tailor.domain.run import ErrorCode, ResumeTailorError, RunError
from resume_tailor.kb import load_kb
from resume_tailor.rendering.latex import Template, load_template
from resume_tailor.runs import Run, start_run
from resume_tailor.yaml_io import YamlFormatError, describe, parse_yaml

# Local variables in tracebacks could reveal personal data or the API key.
app = typer.Typer(no_args_is_help=True, pretty_exceptions_show_locals=False)

ConfigOption = Annotated[Path, typer.Option("--config", help="Run configuration.")]
OutputOption = Annotated[Path, typer.Option("--output", help="Parent folder for run results.")]
DEFAULT_CONFIG = Path("resume-tailor.yaml")
DEFAULT_OUTPUT = Path("output")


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
    run = _start(output)
    try:
        snapshot = load_kb(setup.kb_path)
        run.record_metadata(snapshot, setup.template, model_id=None)
        content = _load_content(content_file)
        build_resume(run, content, snapshot, setup.config, setup.template, date.today())
    except ResumeTailorError as error:
        _finish(run, error)
    else:
        _finish(run)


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
