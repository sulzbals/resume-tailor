# Contract: Command Line

## Commands

| Command | Purpose | Uses the LLM |
|---|---|---|
| `resume-tailor tailor JD_FILE` | Fit report, tailored resume and review report | Yes |
| `resume-tailor fit JD_FILE` | Fit report only | Yes |
| `resume-tailor render CONTENT_FILE` | Resume and review report from a content file | No |

`JD_FILE` is a UTF-8 text file, or `-` for standard input.

| Option | Default | Meaning |
|---|---|---|
| `--config PATH` | `resume-tailor.yaml` | Run configuration |
| `--output DIR` | `output` | Parent folder for run results |

The configuration shape is `RunConfig` in the [domain model](../../../docs/domain-model.md#configuration-example). Relative paths in it are resolved from the configuration file's folder. The LLM key is read from `LITELLM_API_KEY` and is never accepted as an option or in the file.

## Output

The configuration, KB folder and API key are [checked first](../../../docs/stage-contracts.md#setup-checks). If a check fails, no run folder is created.

Each run creates a new folder, `<output>/<run_id>/`. Existing runs are never overwritten.

| File | `tailor` | `fit` | `render` | Content |
|---|---|---|---|---|
| `run.json` | Yes | Yes | Yes | `RunResult` |
| `fit-report.md` | Yes | Yes | No | Requirements, evidence and gaps |
| `content.yaml` | Yes | No | Yes | Editable `GeneratedContent` |
| `review.md` | Yes | No | Yes | Generated text beside its sources, with unsupported numbers marked |
| `resume.tex`, `resume.pdf` | Yes | No | Yes | The resume |
| `compile.log` | Yes | No | Yes | Tectonic output |

A failed run writes the files it completed. Output contains personal data, and `output/` is ignored by git.

Standard output lists the created files. Progress, warnings and errors go to standard error. Each error shows its code, stage, message and affected records.

## Exit codes

| Code | Meaning |
|---|---|
| 0 | Succeeded, possibly with warnings |
| 1 | A setup check or the run failed. On page overflow, the PDF is still written |
| 2 | Invalid command-line usage |

## Content file

`content.yaml` holds `GeneratedContent`. Users normally edit only `text` values.

```yaml
kb_snapshot_id: 3f2a...
headline:
  text: Backend engineer focused on high-traffic Python services
  achievement_ids: [ach-acme-orders]
summary:
  text: Builds and tunes Python services backed by PostgreSQL.
  achievement_ids: [ach-acme-orders]
skill_groups:
  - name: Backend
    skills:
      - { name: Python, achievement_ids: [ach-acme-orders] }
experiences:
  - experience_id: exp-acme
    displayed_title: Backend Engineer
    bullets:
      - text: Rebuilt the order API as an asynchronous service, cutting p95 latency from 900 ms to 200 ms.
        kind: targeted
        primary_achievement_id: ach-acme-orders
```

`kb_snapshot_id` is optional in hand-written files.
