# Quickstart: Validating the Feature

These scenarios prove the feature works once it is implemented. File formats and options are in [contracts/](contracts/).

## Prerequisites

- uv and Tectonic installed, and internet access for the first PDF
- For scenarios 2–4: the LiteLLM proxy running with `GPT-OSS-20B`, and `LITELLM_API_KEY` in `.env`

```bash
uv sync
uv run pytest            # no LLM needed
```

The synthetic profile, configuration, content file and job descriptions are in `examples/`.

## 1. Render without an LLM (User Story 1)

```bash
uv run resume-tailor render examples/content.yaml --config examples/resume-tailor.yaml
```

**Expect:** exit code 0 and a one-page PDF with every job, the exact dates and employers, only the selected degree and no publications. Running it again gives an identical `resume.tex`.

Then change one `primary_achievement_id` to `ach-unknown` in a copy. **Expect:** exit code 1 and `INVALID_EVIDENCE_REFERENCE` naming that ID.

In another copy, add "by 77%" to a bullet. **Expect:** exit code 0 and a warning naming the bullet and 77.

## 2. Fit report (User Story 2)

```bash
uv run --env-file .env resume-tailor fit examples/jobs/python-backend.txt --config examples/resume-tailor.yaml
```

**Expect:** each requirement has one verdict, and the requirement planted without evidence is `missing`. The job text contains an embedded instruction, which has no effect.

## 3. Full run (User Story 3)

```bash
uv run --env-file .env resume-tailor tailor examples/jobs/python-backend.txt --config examples/resume-tailor.yaml
```

**Expect:** within 5 minutes, all files listed in the [CLI contract](contracts/cli.md#output). Every job has a bullet, and the unrelated job has one overall bullet. Read `review.md` and check that every number, tool and activity appears in the source.

## 4. Correct and rebuild

Edit one bullet's `text` in the run's `content.yaml`, stop the proxy, and render that file. **Expect:** a new run folder whose PDF has the new wording and otherwise the same text.

## 5. Quality review (SC-006 to SC-008)

Run scenario 3 for the three sample jobs: Python backend, multi-agent AI and ML platform. For each, use the must-have list the user approved before the model was run, and record how many the fit report found, the unsupported claims in the bullets, summary and headline, and the run time. Correct those claims in `content.yaml`, render again, and confirm that none remain. Then time one run of a sample job with `examples/resume-tailor-50.yaml`, which uses a 50-achievement profile. The 5-minute target applies to that run.
