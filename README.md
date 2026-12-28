# Resume Tailor

Resume Tailor is a command-line tool that builds a one-page PDF resume for a specific job, using only your own career records.

You keep your jobs, achievements and education in a folder of YAML files. For each job description, the tool reports how well your records fit and writes a resume that points to the records behind every sentence.

- **Your facts are copied, not rewritten.** Employers, dates, education and contact details come straight from your files. Job titles and skills are chosen from the ones you recorded.
- **A language model writes the rest:** the headline, summary, skill groups and bullets. You can correct the wording and rebuild the PDF without the model.
- **Every job appears**, with at least one bullet.

> **Read the result before you send it.** The tool checks that each sentence cites a real achievement and warns about numbers missing from it. It cannot tell whether the wording is accurate. Each run includes a `review.md` that shows the text beside its sources.

## Install

You need:

- [uv](https://docs.astral.sh/uv/), which also installs Python 3.12 if needed
- [Tectonic](https://tectonic-typesetting.github.io), which builds the PDF. It downloads LaTeX files the first time, so the first PDF needs internet access
- For `tailor` and `fit`: a [LiteLLM](https://docs.litellm.ai) proxy, or another server with an OpenAI-compatible API that supports JSON schema output

On macOS with Homebrew:

```bash
brew install uv tectonic
```

Then, in this folder:

```bash
uv sync
```

Check the installation by building the example resume. This needs no model:

```bash
uv run resume-tailor render examples/content.yaml --config examples/resume-tailor.yaml
```

The command lists the files it created in a new folder in `output/`.

## Connect the model

1. Create a file named `.env` in this folder with your proxy's key. Git ignores this file.

   ```text
   LITELLM_API_KEY=your-key
   ```

2. Set the proxy's address and model name under `llm` in your [configuration](#configuration). The defaults are `http://localhost:4000/v1` and `GPT-OSS-20B`.

**Before you use real data, check whether your proxy logs prompts and where it sends them.** The model receives job descriptions, achievements, job titles, your total years of work, and your degrees with their dates. It never receives your contact details.

## Use

| Command | Result | Uses the model |
|---|---|---|
| `fit JOB_FILE` | A report on how your records match the job | Yes |
| `tailor JOB_FILE` | The fit report, a resume and a review report | Yes |
| `render CONTENT_FILE` | A resume and a review report from saved text | No |

Save the job description as a text file, then run:

```bash
uv run --env-file .env resume-tailor tailor job.txt
```

This reads `resume-tailor.yaml` in the current folder. Use `--config` to name another file and `--output` to change where results go. To try it with the synthetic example:

```bash
uv run --env-file .env resume-tailor tailor examples/jobs/python-backend.txt --config examples/resume-tailor.yaml
```

A run took 2 to 4 minutes in our tests with a local model. Each run gets its own folder, `output/<date-time>/`:

| File | Content |
|---|---|
| `resume.pdf`, `resume.tex` | The resume and its LaTeX source |
| `review.md` | Each sentence beside the achievements it cites. Read this first |
| `fit-report.md` | The job's requirements, your evidence and the gaps |
| `content.yaml` | The written text, which you can edit |
| `run.json`, `compile.log` | Details of the run, including warnings and errors |

### Correct the wording

Edit the `text` values in the run's `content.yaml`, then rebuild:

```bash
uv run resume-tailor render output/<date-time>/content.yaml
```

Use the same `--config` as before. The result goes to a new folder, and the earlier one stays as it was.

The summary needs the closest reading: in our tests, most unsupported claims were there. See the [evaluation results](specs/001-tailor-resume/evaluation.md).

## Add your own career records

Keep them **outside this folder**, so that they are never committed with the code. The tool only reads them.

1. Copy the example as a starting point:

   ```bash
   cp -R examples/knowledge-base ../career-knowledge-base
   ```

2. Replace the example data. The [format description](specs/001-tailor-resume/contracts/knowledge-base.md) explains every file.
   - `contact.yaml` needs your name, email and location.
   - `experiences/` has one file per job, each with at least one achievement. Delete the example jobs you don't replace.
   - `education.yaml` and `publications.yaml` are optional.
3. Create `resume-tailor.yaml` in this folder, as shown [below](#configuration).
4. Run `fit` on a job description. It checks your files first, and any error names the file or record to fix.

What makes good records:

- **List the most important achievement of each job first.** It leads the bullet for a job that has nothing relevant to the position.
- **Write down results and numbers.** The model is told not to invent them, so a missing result stays missing.
- **List every technology and skill you want shown.** Only skills recorded on an achievement can appear, and one that the job asks for always does.
- **Put every title you would accept in `allowed_titles`.** The tool picks one of them for each resume.

## Configuration

```yaml
knowledge_base:
  path: ../career-knowledge-base   # relative to this file
rendering:
  template: classic
  max_pages: 1                     # 1 or 2
llm:
  base_url: http://localhost:4000/v1
  model: GPT-OSS-20B
bullets:
  max_total: 14
  max_per_experience: 5
sections:
  education: { mode: all }         # or explicit_ids with ids, or most_recent with max_items
  publications: { enabled: false }
```

If the resume is longer than `max_pages`, you still get the PDF, but the run is marked as failed. Nothing is removed to make it fit: lower the bullet limits, shorten the text or allow two pages.

All settings are listed in the [domain model](docs/domain-model.md#configuration-example), and exit codes in the [command-line contract](specs/001-tailor-resume/contracts/cli.md).

## Develop

```bash
uv run pytest                            # no model needed
uv run ruff check
uv run --env-file .env pytest -m llm     # tests with the real model, a few minutes
```

All data in `examples/` is synthetic. Never add real career data to this repository.

| Document | Content |
|---|---|
| [Product specification](docs/product-spec.md) | Goals, scope and rules |
| [Architecture](docs/architecture.md) | Components and dependency rules |
| [Workflow](docs/workflow.md) | Order of the stages |
| [Stage contracts](docs/stage-contracts.md) | Inputs, outputs and failures of each stage |
| [Domain model](docs/domain-model.md) | Data types, configuration and validation rules |
| [Evaluation plan](docs/evaluation-plan.md) | What is tested and how |
| [Decisions](docs/decisions/) | Why evidence comes first, why facts are copied by code, the first version's scope, and model access |
| [Feature specification](specs/001-tailor-resume/spec.md) | Requirements, plan, tasks and evaluation results |
