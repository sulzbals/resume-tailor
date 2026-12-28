---

description: "Task list for tailoring a resume to a job description"
---

# Tasks: Tailor a Resume to a Job Description

**Input**: Design documents from `/specs/001-tailor-resume/`

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/

**Tests**: Included, because the constitution requires automated tests for every deterministic rule and error code, and LLM stages testable with fake replies.

**Organization**: Tasks are grouped by user story. Fields cited as `data-model.md` `Entity.field` follow the definitions that file points to.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependency on an unfinished task)
- **[Story]**: The user story the task belongs to

## Phase 1: Setup

**Purpose**: An installable, testable package

- [X] T001 Create `pyproject.toml` with uv for Python 3.12: package `resume_tailor` in `src/`, the `resume-tailor` command, the dependencies in plan.md, and pytest and ruff for development; commit `uv.lock`
- [X] T002 Create the folders and package files from plan.md under `src/resume_tailor/` and `tests/`, with template and prompt files included as package data in `pyproject.toml`
- [X] T003 Configure ruff and pytest in `pyproject.toml`, with markers `tectonic` (runs by default) and `llm` (off by default)

---

## Phase 2: Foundational

**Purpose**: Domain types and shared fixtures that every story needs

**⚠️ CRITICAL**: No user story work can begin until this phase is complete

- [X] T004 [P] Implement career records and `CareerProfile` in `src/resume_tailor/domain/records.py`, following `data-model.md` `Education.start_date`, `data-model.md` `Education.end_date`, `data-model.md` `Experience.start_date`, `data-model.md` `Experience.end_date` and `data-model.md` `Experience.allowed_titles`
- [X] T005 [P] Implement run configuration types in `src/resume_tailor/domain/config.py`, following `data-model.md` `RecordSelection.mode`, `data-model.md` `RecordSelection.max_items`, `data-model.md` `KnowledgeBaseConfig.type`, `data-model.md` `RenderingConfig.max_pages`, `data-model.md` `BulletBudget.max_total`, `data-model.md` `BulletBudget.max_per_experience`, `data-model.md` `LlmConfig.max_concurrency`, `data-model.md` `LlmConfig.timeout_seconds`, `data-model.md` `RunConfig.language` and `data-model.md` `RunConfig.section_order`
- [X] T006 [P] Implement requirement, match, coverage and fit report types in `src/resume_tailor/domain/evidence.py`, following `data-model.md` `JobRequirement.category`, `data-model.md` `JobRequirement.priority`, `data-model.md` `EvidenceMatch.evidence_type`, `data-model.md` `EvidenceMatch.relevance_score` and `data-model.md` `RequirementCoverage.verdict`
- [X] T007 [P] Implement bullet plan and generated content types in `src/resume_tailor/domain/content.py`, following `data-model.md` `BulletPlan.kind`, `data-model.md` `ResumeBullet.kind`, `data-model.md` `GroundedText.achievement_ids`, `data-model.md` `Skill.achievement_ids`, `data-model.md` `SkillGroup.skills` and `data-model.md` `GeneratedExperienceContent.bullets`
- [X] T008 Implement `SelectedCanonicalData`, `ResumeExperience` and `ResumeDocument` in `src/resume_tailor/domain/document.py`, following `data-model.md` `ResumeExperience.start_date`, `data-model.md` `ResumeExperience.end_date`, `data-model.md` `ResumeExperience.bullets`, `data-model.md` `ResumeDocument.language` and `data-model.md` `ResumeDocument.section_order` (depends on T004, T005, T007)
- [X] T009 Implement error codes, `RunError`, `RunMetadata`, `RunResult` and one exception that carries a `RunError` in `src/resume_tailor/domain/run.py`, following `data-model.md` `RunError.code` and `data-model.md` `RunResult.status` (depends on T006, T008)
- [X] T010 [P] Test that domain types accept the documented examples and reject unknown fields and invalid values in `tests/unit/test_domain.py`
- [X] T011 [P] Test the import rules in plan.md in `tests/unit/test_architecture.py`: `domain` imports no other internal module, and deterministic modules never import `llm` or `workflow`
- [X] T012 Create a synthetic profile in `examples/knowledge-base/` in the format of `contracts/knowledge-base.md`: four jobs, one of them unrelated to software, three degrees, two publications, one achievement without a result, and special characters in names and links. Also create a synthetic 50-achievement profile in `examples/knowledge-base-50/`, used only for timing (SC-008)
- [X] T013 Create `examples/resume-tailor.yaml`, selecting one degree and disabling publications, and `examples/content.yaml` in the format of `contracts/cli.md`, covering every job in `examples/knowledge-base/`. Also create `examples/resume-tailor-50.yaml`, which points to `examples/knowledge-base-50/` (depends on T012)

**Checkpoint**: Types and synthetic data are ready

---

## Phase 3: User Story 1 - Produce a resume from career data and prepared text (Priority: P1) 🎯 MVP

**Goal**: Turn structured career data and a content file into a checked PDF, without an LLM.

**Independent Test**: Quickstart scenario 1.

### Tests for User Story 1

> Write these first and confirm they fail

- [X] T014 [P] [US1] Test KB loading in `tests/unit/test_kb.py`: file order, nested achievements, a stable snapshot ID that changes with content, no writes to the KB, and every KB loading error code in `docs/stage-contracts.md`
- [X] T015 [P] [US1] Test section policies in `tests/unit/test_section_policies.py`: each mode, ordering of ongoing, undated and tied records, repeated and unknown IDs, and invalid option combinations
- [X] T016 [P] [US1] Test assembly in `tests/unit/test_assembly.py`: each assembly invariant in `docs/domain-model.md`, each assembly error code, removal of disabled and empty sections, and years of experience with overlapping jobs
- [X] T017 [P] [US1] Test the LaTeX renderer in `tests/unit/test_latex.py`: escaping in text and links, date formats, disabled sections absent, identical output for identical input, and `RENDER_FAILED` when the LaTeX cannot be produced
- [X] T018 [P] [US1] Test the number warning in `tests/unit/test_number_check.py`: "77%" without a source, "3" and "three", "2,000" and "2000", and calculated years accepted in the summary only
- [X] T019 [P] [US1] Test PDF compilation in `tests/integration/test_pdf.py`: page count, overflow that still returns the PDF, invalid LaTeX, a character missing from the font, and a timeout
- [X] T020 [P] [US1] Test the `render` command in `tests/integration/test_render_command.py`: files and exit codes in `contracts/cli.md`, all jobs present with exact facts, an unknown achievement ID, a malformed content file, a changed KB, `INVALID_CONFIG` and `KB_NOT_FOUND` without a run folder, success without an API key, and no network request to an LLM
- [X] T021 [P] [US1] Test run folders in `tests/unit/test_runs.py`: career data version, template version and model recorded in `run.json`, no model recorded for `render`, an earlier run never overwritten, and completed files kept when a run fails

### Implementation for User Story 1

- [X] T022 [P] [US1] Implement KB loading, validation and the snapshot ID in `src/resume_tailor/kb.py`, following `contracts/knowledge-base.md`
- [X] T023 [P] [US1] Implement section policies and job ordering in `src/resume_tailor/selection.py`, following the selection rules in `docs/domain-model.md`
- [X] T024 [US1] Implement the Static Data Loader, years of experience and resume assembly in `src/resume_tailor/assembly.py` (depends on T022, T023)
- [X] T025 [P] [US1] Create the `classic` template and its manifest (version, supported sections, page limit) in `src/resume_tailor/rendering/templates/classic/`
- [X] T026 [US1] Implement escaping, date formatting and template rendering in `src/resume_tailor/rendering/latex.py` (depends on T025)
- [X] T027 [P] [US1] Implement compilation with Tectonic, log checks and page counting in `src/resume_tailor/rendering/pdf.py`, following research.md R10
- [X] T028 [US1] Implement the number warning and the review report in `src/resume_tailor/reports.py`, including a notice that wording is not automatically verified
- [X] T029 [US1] Implement run folders, metadata and result files in `src/resume_tailor/runs.py`; never overwrite an earlier run, and keep completed files when a run fails
- [X] T030 [US1] Implement configuration loading, the configuration and KB folder checks, and the `render` command in `src/resume_tailor/cli.py`, following `contracts/cli.md` and the setup checks in `docs/stage-contracts.md` (depends on T024, T026, T027, T028, T029)
- [X] T031 [US1] Run quickstart scenario 1 with `examples/content.yaml`, inspect the PDF by eye, and fix template problems in `src/resume_tailor/rendering/templates/classic/`

**Checkpoint**: The user can build a resume from their own data and wording

---

## Phase 4: User Story 2 - See how well my experience fits a job (Priority: P2)

**Goal**: Produce a fit report showing requirements, evidence and gaps.

**Independent Test**: Quickstart scenario 2.

### Tests for User Story 2

> Write these first and confirm they fail

- [X] T032 [P] [US2] Create a fake LLM client in `tests/fakes.py` that returns prepared replies and records every request
- [X] T033 [P] [US2] Test the LLM adapter in `tests/unit/test_llm_client.py`: request settings, truncated and invalid replies, the three-attempt limit, the validation error included after an invalid reply, authentication failure without retry, timeouts, and a key that never appears in errors or logs
- [X] T034 [US2] Test decomposition and ranking in `tests/unit/test_fit_stages.py`: label-to-priority conversion and limits, empty job descriptions, empty matches, zero scores dropped, unknown IDs rejected, immediate splitting after truncation or a timeout without skipping achievements, the two-split limit, and coverage verdicts (depends on T032)
- [X] T035 [US2] Test the `fit` command in `tests/integration/test_fit_command.py`: one verdict per requirement, missing requirements shown, evidence from several employers, files and exit codes in `contracts/cli.md`, `MISSING_API_KEY` without a run folder, a missing job description file, and no contact detail in any request (depends on T032)

### Implementation for User Story 2

- [X] T036 [US2] Implement the LiteLLM adapter in `src/resume_tailor/llm/client.py`, following `contracts/llm.md`
- [X] T037 [P] [US2] Write the decomposition and ranking prompts in `src/resume_tailor/llm/prompts/`, with untrusted text delimited and an explicit empty answer for ranking (research.md R5, R6)
- [X] T038 [US2] Implement decomposition, ranking (achievements, and education in a separate call) and coverage in `src/resume_tailor/llm/stages.py` (depends on T036, T037)
- [X] T039 [US2] Implement the fit graph in `src/resume_tailor/workflow.py`, with ranking fan-out limited by `max_concurrency` and time recorded per stage (depends on T038)
- [X] T040 [US2] Add the fit report to `src/resume_tailor/reports.py`
- [X] T041 [US2] Add the `fit` command to `src/resume_tailor/cli.py`, with the API key check and progress on standard error (depends on T039, T040)
- [X] T042 [P] [US2] Write three synthetic job descriptions in `examples/jobs/`: `python-backend.txt` (with an embedded instruction and one requirement without evidence), `multi-agent-ai.txt` and `ml-platform.txt`. Draft the must-have list of each in `specs/001-tailor-resume/evaluation.md` for the user to approve
- [X] T043 [US2] **Stop until the user approves the must-have lists from T042.** Then add an opt-in real-model test in `tests/llm/test_fit_real.py`: valid output, the embedded instruction ignored, and the planted gap reported as missing (depends on T041, T042)
- [X] T044 [US2] Compare the approved must-have lists with real fit reports for the three sample jobs and record the results in `specs/001-tailor-resume/evaluation.md`; revise the prompts in `src/resume_tailor/llm/prompts/` if fewer than 90% are found (SC-006) (depends on T043)

**Checkpoint**: The user can judge a job before applying

---

## Phase 5: User Story 3 - Get a tailored resume in one run (Priority: P3)

**Goal**: Produce the fit report, tailored PDF and review report from one command.

**Independent Test**: Quickstart scenarios 3 and 4.

### Tests for User Story 3

> Write these first and confirm they fail

- [X] T045 [P] [US3] Test achievement selection in `tests/unit/test_achievement_selection.py`: at least one bullet per job, overall bullets, both budget limits, a budget smaller than the number of jobs, unverified matches ignored, ties, and repeatable results
- [X] T046 [P] [US3] Test the writing stages in `tests/unit/test_writing_stages.py`: bullets given matched requirements only, summary and headline given all requirements, "not recorded" for a missing result, no requirements for overall bullets, title fallback, titles and skills limited to allowed values, recorded skills named by a requirement always included even when the match is unverified or the LLM omits them, citations assigned by code, and no contact details in requests
- [X] T047 [P] [US3] Test the `tailor` command in `tests/integration/test_tailor_command.py`: all output files, every job present, no targeted bullet based on missing or unverified evidence, no skill that is not recorded, a number warning, an LLM failure partway through, and a job description with no usable evidence
- [X] T048 [P] [US3] Test correction in `tests/integration/test_edit_and_render.py`: after editing one bullet in `content.yaml`, only that text changes in `resume.tex` and no LLM request is made

### Implementation for User Story 3

- [X] T049 [US3] Implement achievement selection in `src/resume_tailor/selection.py`, following stage 4a in `docs/stage-contracts.md`
- [X] T050 [P] [US3] Write the title, bullet, skills, summary and headline prompts in `src/resume_tailor/llm/prompts/`, starting from the tested wording described in research.md R4
- [X] T051 [US3] Implement the writing stages in `src/resume_tailor/llm/stages.py`, following `contracts/llm.md` (depends on T050)
- [X] T052 [US3] Extend the graph in `src/resume_tailor/workflow.py` with selection, writing, assembly, rendering and compilation (depends on T049, T051)
- [X] T053 [US3] Add the `tailor` command to `src/resume_tailor/cli.py` with the same API key check, and save `content.yaml` before assembly, so generated text survives a later failure (depends on T052)
- [X] T054 [US3] Add an opt-in real-model test in `tests/llm/test_tailor_real.py` that completes a run and checks citations and output files (depends on T053)
- [X] T055 [US3] Run the three sample jobs, compare every bullet, summary and headline with its sources, correct unsupported claims in `content.yaml` and render again, time one more run with `examples/resume-tailor-50.yaml`, and record unsupported claims before and after correction, warnings and run times in `specs/001-tailor-resume/evaluation.md`, marking SC-008 as missed if the 50-achievement run takes more than 5 minutes; revise the prompts in `src/resume_tailor/llm/prompts/` and the output token limits where needed (SC-007, SC-008)

**Checkpoint**: The full workflow works end to end

---

## Phase 6: Polish & Cross-Cutting Concerns

- [X] T056 [P] Update `README.md` with installation, setup, the three commands, how to create a real KB, and a note to check the proxy's prompt logging first
- [X] T057 [P] Test in `tests/unit/test_error_codes.py` that every error code is raised by at least one test and has a readable message (SC-009)
- [X] T058 Compare `docs/` with the finished behavior and correct any differences
- [X] T059 Run every scenario in `specs/001-tailor-resume/quickstart.md` from a clean checkout, along with `uv run pytest` and `uv run ruff check`

---

## Phase 7: Follow-up Fixes

- [X] T060 Check section policies, section order and the bullet budget in `tailor` before the first LLM call, as described in `docs/stage-contracts.md` (Configuration checks before tailoring), with a test in `tests/integration/test_tailor_command.py` that no model call is made (FR-026)

---

## Dependencies & Execution Order

### Phase Dependencies

```text
Setup → Foundational → US1 → US2 → US3 → Polish
```

- **US1** depends only on Phase 2.
- **US2** needs T022 (KB loading) and T029–T030 (run folders and CLI) from US1. Its LLM work (T032, T033, T036, T037, T042) can start after Phase 2.
- **US3** depends on US1 and US2.
- T044 comes before US3: missed requirements would weaken everything built on them.

### Within Each Story

- Tests are written first and fail before implementation.
- Tasks that change the same file run in order: `selection.py` (T023, T049), `stages.py` (T038, T051), `workflow.py` (T039, T052), `reports.py` (T028, T040), `cli.py` (T030, T041, T053).

### Parallel Opportunities

- **Phase 2**: T004–T007 together, then T010 and T011 once T009 is done.
- **US1**: tests T014–T021 together; then T022, T023, T025 and T027.
- **US2**: T032 and T033 together; T037 and T042 alongside T036.
- **US3**: tests T045–T048 together; T049 alongside T050.
- **Real-model tasks** (T043, T044, T054, T055) should not overlap when their time is measured, because parallel requests slow each other down.

## Parallel Example: User Story 1

```text
T014 KB loading tests in tests/unit/test_kb.py
T015 Section policy tests in tests/unit/test_section_policies.py
T016 Assembly tests in tests/unit/test_assembly.py
T017 Renderer tests in tests/unit/test_latex.py
```

## Implementation Strategy

### MVP First

1. Complete Phases 1–3 (T001–T031).
2. **Stop and validate**: build a resume from the synthetic data, then try real data. Nothing is sent to an LLM at this stage.

### Incremental Delivery

1. **US1**: build a PDF from your own data and wording.
2. **US2**: add fit reports, and confirm that requirements are found reliably.
3. **US3**: add generated wording, and review its accuracy on the sample jobs.

Commit after each task or logical group, and stop at each checkpoint to validate.
