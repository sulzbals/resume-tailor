import shutil
from contextlib import contextmanager
from pathlib import Path

import pytest
import yaml

from resume_tailor.assembly import assemble, load_static_data
from resume_tailor.domain.config import RunConfig
from resume_tailor.domain.content import GeneratedContent
from resume_tailor.domain.run import ResumeTailorError
from resume_tailor.kb import load_kb
from resume_tailor.rendering.latex import load_template

ROOT = Path(__file__).parents[1]
EXAMPLES = ROOT / "examples"


@pytest.fixture
def kb_dir(tmp_path: Path) -> Path:
    """A writable copy of the synthetic knowledge base."""
    return Path(shutil.copytree(EXAMPLES / "knowledge-base", tmp_path / "kb"))


@pytest.fixture
def content_data() -> dict:
    return yaml.safe_load((EXAMPLES / "content.yaml").read_text("utf-8"))


@pytest.fixture
def edit_yaml():
    """Load a YAML file, let the caller change it, and save it again."""

    def edit(path: Path, change) -> None:
        data = yaml.safe_load(path.read_text("utf-8"))
        change(data)
        path.write_text(yaml.safe_dump(data, allow_unicode=True, sort_keys=False), "utf-8")

    return edit


@pytest.fixture
def fails_with():
    """Check that a block stops with the expected structured error."""

    @contextmanager
    def check(code: str, *record_ids: str):
        with pytest.raises(ResumeTailorError) as caught:
            yield caught
        error = caught.value.error
        assert error.code == code, error
        assert error.message and error.stage
        assert set(record_ids) <= set(error.record_ids), error

    return check


@pytest.fixture
def snapshot():
    return load_kb(EXAMPLES / "knowledge-base")


@pytest.fixture
def config() -> RunConfig:
    return RunConfig.model_validate(
        yaml.safe_load((EXAMPLES / "resume-tailor.yaml").read_text("utf-8"))
    )


@pytest.fixture
def template():
    return load_template("classic")


@pytest.fixture
def make_document(snapshot, config, template, content_data):
    """Assemble the example, after optional changes to its content or configuration."""

    def make(content=None, config=config, snapshot=snapshot):
        document, _ = assemble(
            GeneratedContent.model_validate(content or content_data),
            load_static_data(snapshot, config.sections),
            snapshot.profile.achievements,
            config,
            template,
        )
        return document

    return make
