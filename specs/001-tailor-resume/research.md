# Research: Tailor a Resume to a Job Description

**Date**: 2026-12-23 | **Plan**: [plan.md](plan.md)

Findings marked **measured** come from short tests on the development machine with synthetic data: a one-paragraph job description and 50 short achievements, sent through the user's LiteLLM proxy to `GPT-OSS-20B`. Each case ran once or twice, so they guide the design but are not benchmarks.

## R1. Language and packaging

- **Decision**: Python 3.12, managed with uv, as one installable package with a `src/` layout.
- **Rationale**: uv was requested. LangGraph needs Python 3.11 or later, and 3.12 is already installed.
- **Alternatives considered**: Python 3.15, the system default. It is newer than some dependencies may support.

## R2. LLM access

- **Decision**: Call the LiteLLM proxy through its OpenAI-compatible API with the `openai` package. Defaults: base URL `http://localhost:4000/v1`, model `GPT-OSS-20B`. The key comes from the `LITELLM_API_KEY` environment variable.
- **Rationale**: The proxy already handles routing. One small adapter is the only code that knows about the provider.
- **Alternatives considered**: the `litellm` package (duplicates the proxy); LangChain chat models (an extra layer with no need here).

## R3. Structured output

- **Decision**: Send a strict JSON schema with every request, then validate the reply with Pydantic and check all IDs in code.
- **Rationale**: **Measured**: 14 of 16 replies matched the schema. The two failures were both the runaway described in R5.
- **Notes**: Changing `reasoning_effort` from low to medium gave identical output and token counts, so this route appears to ignore it. It is not used.

## R4. Job-aware writing

- **Decision**: The writer receives the requirements matched to each achievement and may draw explicit parallels. Prompts require all facts to come from the achievement and say when no result is recorded.
- **Rationale**: The user prefers tailored wording and will correct odd results by hand. See [ADR-004](../../docs/decisions/004-llm-access-and-job-aware-writing.md).
- **Measured**, across three prompt versions:
  - A bare "Target requirement: Kafka" gave "still targeting Kafka integration".
  - A prompt asking for parallels gave good ones, but for an achievement without a result it invented "reduced deployment time by 40%" and CI/CD work.
  - Adding "Result: not recorded" and a rule that every fact comes from the achievement gave six bullets with no invented numbers. Example: "Deployed internal services using Docker Compose on VMs, demonstrating container orchestration skills transferable to Kubernetes production environments."
- **Alternatives considered**: hiding the requirements, or passing only shared terms. Both are safer but less tailored.

**Open risk**: the model still embellishes ("reliable", "reusable") and can shift meaning, as when "failed jobs" became "failed job rate". Unsupported numbers produce a warning; only the user's review catches the rest.

## R5. Runaway responses

- **Decision**: Tell the model to return an empty list when nothing is relevant. Set an output token limit and a timeout on every call. Treat a truncated reply as invalid.
- **Rationale**: **Measured**: for a requirement with no evidence, the first prompt timed out after 50 seconds, listing irrelevant achievements with a score of 0. The revised prompt returned an empty list in 2 seconds.
- **Limits**: set per stage in the [LLM contract](contracts/llm.md). **Measured**: about 33 tokens per second, with complete replies of up to 298 tokens for decomposition, 655 for ranking and 190 for a bullet. At that speed every limit fits within the 90-second timeout. Skills, summary, title and headline replies were not measured.
- **Retry rule**: up to three attempts, with the validation error included after an invalid reply, because repeated prompts at temperature 0 gave identical answers in testing. A ranking call that is truncated or times out is split at once instead of repeated, at most twice (halves, then quarters), so none is silently skipped. Three 90-second timeouts would otherwise use 4.5 of the 5 minutes. Zero-score matches count as irrelevant.

## R6. Requirement priority

- **Decision**: The model returns a label (critical, high, medium, low). Code converts it to 5, 4, 3 or 1, then keeps must-haves at 4 or above and nice-to-haves at 2 or below.
- **Rationale**: **Measured**: asked for a number with 5 as most important, the model gave Python 1 and Kafka 5, though both were must-haves. Labels gave a sensible order.
- **Risk**: an early run missed the duty to design and run high-traffic APIs. SC-006 was measured later and met; see [evaluation.md](evaluation.md).
- **Rewording**: the reply has a field for the posting's own words before the description. **Measured**: without it, the model copied two of three postings nearly word for word despite the instructions.

## R7. Speed

- **Decision**: One request at a time by default, with `llm.max_concurrency` configurable.
- **Rationale**: **Measured on 2026-12-28**, replacing an earlier four-call test that suggested the model takes one request at a time. The proxy does handle parallel requests, but each call then takes longer:

  | Ranking calls | 1 at a time | 2 at a time | 4 at a time |
  |---|---|---|---|
  | 4 calls, 11 achievements | 20–22 s | 14 s | 12–15 s |
  | 16 calls, 50 achievements | 106 s | 100 s | 84 s |
  | Longest call, 50 achievements | 22 s | 49 s | 67 s |

  With 50 achievements, the gain is small and the longest call comes close to the 90-second timeout. A full run at 4 took 248 s, against 218 s at 1. With a small profile, `max_concurrency: 4` is worth trying.
- **Estimate** for 50 achievements, 15 requirements and 14 bullets:

| Step | Calls | Seconds per call | Total |
|---|---|---|---|
| Decomposition | 1 | 5–10 | 10 s |
| Ranking | 15 | 2–12 | 120 s |
| Bullets | 14 | 2–5 | 55 s |
| Titles, skills, summary, headline | up to 8 | about 5 | 40 s |
| **Total** | | | **about 4 minutes** |

This fits the 5-minute target with little margin. Longer achievement records, retries or a cold model start (22 seconds for the first call) could exceed it.

## R8. Orchestration

- **Decision**: LangGraph runs the tailoring and fit-report modes, with `Send` for ranking fan-out. Stages are plain functions that do not import LangGraph. Render mode calls the deterministic functions directly.
- **Rationale**: This follows the constitution and keeps each stage testable alone.
- **Alternatives considered**: checkpoints. There is no resume or approval flow in this feature.

## R9. Career data and content files

- **Decision**: YAML files, laid out as described in the [knowledge base contract](contracts/knowledge-base.md), read with PyYAML's safe loader. Achievements are nested under their job. The snapshot ID is a SHA-256 hash of file paths and contents.
- **Rationale**: Hand-edited data needs a readable format with multi-line text. Nesting avoids repeating job IDs.
- **Alternatives considered**: JSON (awkward to edit); one large file (hard to navigate); a database (unnecessary).

## R10. LaTeX and PDF

- **Decision**: Jinja2 templates with LaTeX-safe delimiters and automatic escaping. Tectonic compiles with `--untrusted --keep-logs` and a 60-second timeout. `pypdf` counts pages.
- **Rationale**: **Measured** with Tectonic 0.17.0: a page with accents and special characters compiled in 0.3 seconds, also with `--only-cached`. LaTeX errors give a non-zero exit code.
- **Missing characters**: Tectonic exits successfully even when the font lacks a character, so the character disappears from the PDF. The log is therefore searched for "Missing character", and any hit fails the run with `COMPILATION_FAILED`.
- **Font**: Fira Sans, without ligatures. **Measured** with pypdf and macOS PDFKit: Source Sans, Lato, Carlito and TeX Gyre Heros lost spaces or changed hyphens in extracted text, which applicant tracking systems read. Fira Sans did not.
- **Network**: Tectonic downloads support files the first time a template is used. Later runs can work offline.

## R11. Command line

- **Decision**: Typer, with three commands: `tailor`, `fit` and `render`.
- **Alternatives considered**: `argparse`, which needs more code for the same help and validation.

## R12. Testing

- **Decision**: pytest, with a fake LLM client that returns prepared replies and records every request. Tests that need the real model or Tectonic are marked, and model tests are off by default.
- **Rationale**: The constitution requires deterministic rules to be tested without network or LLM. Recorded requests also let tests confirm that contact details are never sent.

## R13. Where data goes

- The user confirmed that the proxy serves this model from another host. Job descriptions and achievements therefore leave this machine; contact details do not.
- LiteLLM can be configured to log prompts. The user should check the proxy's logging before using real career data.
