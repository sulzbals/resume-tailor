"""One new folder per run, holding its files and result."""

from datetime import datetime
from pathlib import Path

from resume_tailor.domain.content import GeneratedContent
from resume_tailor.domain.run import ResumeTailorError, RunMetadata, RunResult
from resume_tailor.kb import KbSnapshot
from resume_tailor.rendering.latex import Template
from resume_tailor.yaml_io import dump_yaml


class Run:
    """Collects the result while the run progresses. Files are written as they are ready."""

    def __init__(self, path: Path, started_at: datetime) -> None:
        self.path = path
        self.started_at = started_at
        self.result = RunResult(status="failed")  # until finish() says otherwise

    def record_metadata(
        self, snapshot: KbSnapshot, template: Template, model_id: str | None
    ) -> None:
        self.result.metadata = RunMetadata(
            run_id=self.path.name,
            started_at=self.started_at,
            kb_snapshot_id=snapshot.snapshot_id,
            kb_commit=snapshot.commit,
            kb_schema_version=snapshot.profile.schema_version,
            template_id=template.manifest.id,
            template_version=template.manifest.version,
            model_id=model_id,
        )

    def write(self, name: str, text: str) -> Path:
        path = self.path / name
        path.write_text(text, "utf-8")
        return path

    def save_content(self, content: GeneratedContent) -> None:
        path = self.write("content.yaml", dump_yaml(content.model_dump(mode="json")))
        self.result.content_path = str(path)

    def finish(self, error: ResumeTailorError | None = None) -> RunResult:
        if error:
            self.result.errors.append(error.error)
        self.result.status = "failed" if self.result.errors else "succeeded"
        self.write("run.json", self.result.model_dump_json(indent=2) + "\n")
        return self.result

    def files(self) -> list[Path]:
        return sorted(self.path.iterdir())


def start_run(output: Path, now: datetime) -> Run:
    """Create `<output>/<run_id>/`. A second run in the same second gets a suffix."""
    output.mkdir(parents=True, exist_ok=True)
    base = now.strftime("%Y%m%d-%H%M%S")
    attempt = 1
    while True:
        path = output / (base if attempt == 1 else f"{base}-{attempt}")
        try:
            path.mkdir()
        except FileExistsError:
            attempt += 1
        else:
            return Run(path, now)
