import json
from datetime import UTC, datetime

import pytest

from resume_tailor.domain.content import GeneratedContent
from resume_tailor.domain.run import ErrorCode, ResumeTailorError, RunResult
from resume_tailor.runs import start_run

NOW = datetime(2026, 1, 2, 3, 4, 5, tzinfo=UTC)
ERROR = ResumeTailorError(ErrorCode.RENDER_FAILED, "latex generation", "x")


def saved(run) -> RunResult:
    return RunResult.model_validate_json((run.path / "run.json").read_text("utf-8"))


@pytest.mark.parametrize("model", ["GPT-OSS-20B", None])
def test_records_versions_and_model(tmp_path, snapshot, template, model):
    run = start_run(tmp_path / "new" / "output", NOW)
    run.record_metadata(snapshot, template, model_id=model)
    run.finish()
    metadata = saved(run).metadata
    assert saved(run).status == "succeeded"
    assert metadata.run_id == run.path.name
    assert metadata.started_at == NOW
    assert metadata.kb_snapshot_id == snapshot.snapshot_id
    assert (metadata.kb_schema_version, metadata.template_id) == ("1", "classic")
    assert metadata.template_version == template.manifest.version
    assert metadata.model_id == model


def test_earlier_runs_are_never_overwritten(tmp_path):
    runs = []
    for i in range(3):
        run = start_run(tmp_path, NOW)
        (run.path / "marker").write_text(str(i))
        runs.append(run)
    assert len({run.path for run in runs}) == 3
    assert [(run.path / "marker").read_text() for run in runs] == ["0", "1", "2"]


def test_failed_run_keeps_completed_files(tmp_path, content_data):
    run = start_run(tmp_path, NOW)
    run.save_content(GeneratedContent.model_validate(content_data))
    run.finish(ERROR)
    result = saved(run)
    assert result.status == "failed"
    assert result.metadata is None
    assert result.errors[0].code == "RENDER_FAILED"
    assert result.content_path and (run.path / "content.yaml").is_file()


def test_saved_content_can_be_loaded_again(tmp_path, content_data):
    import yaml

    content = GeneratedContent.model_validate(content_data)
    run = start_run(tmp_path, NOW)
    run.save_content(content)
    text = (run.path / "content.yaml").read_text("utf-8")
    assert GeneratedContent.model_validate(yaml.safe_load(text)) == content


def test_result_file_is_readable_json(tmp_path):
    run = start_run(tmp_path, NOW)
    run.result.warnings.append("Açúcar")
    run.finish()
    text = (run.path / "run.json").read_text("utf-8")
    assert json.loads(text)["warnings"] == ["Açúcar"] and "Açúcar" in text
