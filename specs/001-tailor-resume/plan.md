# Implementation Plan: Tailor a Resume to a Job Description

**Branch**: `001-tailor-resume` | **Date**: 2026-12-23 | **Spec**: [spec.md](./spec.md)

## Summary

A local command-line tool reads career data from YAML, matches it to a job description and produces a fit report and a tailored PDF. An LLM decomposes the job, ranks evidence and writes text. Code selects achievements, assembles the document, checks citations and warns about numbers missing from the source. The writer sees the matched job requirements, so it can draw parallels to them.

## Technical Context

**Language/Version**: Python 3.12, managed with uv

**Primary Dependencies**: LangGraph, Pydantic 2, `openai` (client for the LiteLLM proxy), Typer, PyYAML, Jinja2, pypdf; Tectonic as an external program

**Storage**: Files only: a read-only YAML knowledge base and one output folder per run

**Testing**: pytest with a fake LLM client; opt-in tests for the real model

**Target Platform**: macOS on Apple silicon; nothing platform-specific is planned

**Project Type**: Command-line application

**Performance Goals**: A tailored resume within 5 minutes for 50 achievements; estimated at about 4 minutes

**Constraints**: LLM calls run one at a time by default, because parallel calls gain little with 50 achievements. Contact details are never sent to it. Rendering works without an LLM.

**Scale/Scope**: One user, up to about 50 achievements and 10 jobs, one template

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Principle | Before research | After design |
|---|---|---|
| I. Canonical facts never generated | Pass | Pass: facts are copied by code; titles and skills come from closed lists |
| II. Evidence before wording | Pass | Pass: selection precedes writing, and code assigns bullet citations |
| III. Job description untrusted | Pass | Pass: it guides emphasis, while prompts require facts to come from achievements ([ADR-004](../../docs/decisions/004-llm-access-and-job-aware-writing.md)) |
| IV. Deterministic where possible | Pass | Pass: the deterministic modules do not import the LLM adapter; a test enforces this |
| V. Typed contracts, visible failure | Pass | Pass: truncated replies and missing characters are detected and reported |
| VI. Honest limits | Pass | Pass: every assembled resume gets a review report with a clear notice |
| VII. Simplicity | Pass | Pass: no database, index, checkpoints or service |
| Technical and privacy constraints | Pass | Pass: domain types are independent; the key comes from the environment |

No violations need justification.

## Project Structure

### Documentation (this feature)

```text
specs/001-tailor-resume/
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── evaluation.md        # must-have lists and results of real-model runs
├── contracts/
│   ├── cli.md
│   ├── knowledge-base.md
│   └── llm.md
└── tasks.md             # created later by /speckit-tasks
```

### Source Code (repository root)

```text
pyproject.toml
src/resume_tailor/
├── domain/              # Pydantic types and error codes; no other internal imports
├── yaml_io.py           # strict YAML reading, shared
├── kb.py                # load, validate and hash the knowledge base
├── selection.py         # section policies and achievement selection
├── assembly.py          # static data loader and resume assembly
├── llm/
│   ├── client.py        # LiteLLM adapter: schema, limits, retries
│   ├── prompts/         # one prompt per stage
│   └── stages.py        # decomposition, ranking and writing
├── rendering/
│   ├── latex.py         # escaping, formatting and templates
│   ├── pdf.py           # Tectonic, log checks and page count
│   └── templates/classic/
├── reports.py           # fit and review reports, number warning
├── build.py             # written content to PDF: assembly, reports, LaTeX, compilation
├── workflow.py          # LangGraph graph
├── runs.py              # run folder, metadata and result files
└── cli.py
examples/                # synthetic profile, configuration, content and jobs
tests/
├── fakes.py             # stand-in for the model
├── unit/
├── integration/         # full runs with the fake LLM; PDF tests with Tectonic
└── llm/                 # opt-in tests with the real model
```

**Structure Decision**: One package. Only `workflow` and `cli` may import `llm`; the other modules are deterministic and never import `llm` or `workflow`.

## Build Order

1. **User Story 1**: domain types, KB loading, assembly, rendering and the `render` command. Needs no LLM.
2. **User Story 2**: LLM adapter, decomposition, ranking and the `fit` command.
3. **User Story 3**: achievement selection, writing stages and the `tailor` command.

## Risks

| Risk | Response |
|---|---|
| The model overstates a parallel or invents a detail | Check wording on the sample jobs at the end of Story 3 (T055) and revise the prompts if needed; unsupported numbers are flagged; the user reviews the rest and corrects the content file |
| Decomposition misses requirements | Measure SC-006 on the three sample jobs before starting Story 3 |
| Runs exceed 5 minutes | Record time per stage; shorten ranking rationales first |
| The proxy logs prompts | The user checks its logging before using real data |

## Complexity Tracking

No constitution violations.
