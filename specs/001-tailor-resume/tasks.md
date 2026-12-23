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

- [ ] T001 Create `pyproject.toml` with uv for Python 3.12: package `resume_tailor` in `src/`, the `resume-tailor` command, the dependencies in plan.md, and pytest and ruff for development; commit `uv.lock`
- [ ] T002 Create the folders and package files from plan.md under `src/resume_tailor/` and `tests/`, with template and prompt files included as package data in `pyproject.toml`
- [ ] T003 Configure ruff and pytest in `pyproject.toml`, with markers `tectonic` (runs by default) and `llm` (off by default)

---

## Phase 2: Foundational

**Purpose**: Domain types and shared fixtures that every story needs

**⚠️ CRITICAL**: No user story work can begin until this phase is complete

- [ ] T004 [P] Implement career records and `CareerProfile` in `src/resume_tailor/domain/records.py`, following `data-model.md` `Education.start_date`, `data-model.md` `Education.end_date`, `data-model.md` `Experience.start_date`, `data-model.md` `Experience.end_date` and `data-model.md` `Experience.allowed_titles`
- [ ] T005 [P] Implement run configuration types in `src/resume_tailor/domain/config.py`, following `data-model.md` `RecordSelection.mode`, `data-model.md` `RecordSelection.max_items`, `data-model.md` `KnowledgeBaseConfig.type`, `data-model.md` `RenderingConfig.max_pages`, `data-model.md` `BulletBudget.max_total`, `data-model.md` `BulletBudget.max_per_experience`, `data-model.md` `LlmConfig.max_concurrency`, `data-model.md` `LlmConfig.timeout_seconds`, `data-model.md` `RunConfig.language` and `data-model.md` `RunConfig.section_order`
- [ ] T006 [P] Implement requirement, match, coverage and fit report types in `src/resume_tailor/domain/evidence.py`, following `data-model.md` `JobRequirement.category`, `data-model.md` `JobRequirement.priority`, `data-model.md` `EvidenceMatch.evidence_type`, `data-model.md` `EvidenceMatch.relevance_score` and `data-model.md` `RequirementCoverage.verdict`
- [ ] T007 [P] Implement bullet plan and generated content types in `src/resume_tailor/domain/content.py`, following `data-model.md` `BulletPlan.kind`, `data-model.md` `ResumeBullet.kind`, `data-model.md` `GroundedText.achievement_ids`, `data-model.md` `Skill.achievement_ids`, `data-model.md` `SkillGroup.skills` and `data-model.md` `GeneratedExperienceContent.bullets`
- [ ] T008 Implement `SelectedCanonicalData`, `ResumeExperience` and `ResumeDocument` in `src/resume_tailor/domain/document.py`, following `data-model.md` `ResumeExperience.start_date`, `data-model.md` `ResumeExperience.end_date`, `data-model.md` `ResumeExperience.bullets`, `data-model.md` `ResumeDocument.language` and `data-model.md` `ResumeDocument.section_order` (depends on T004, T005, T007)
- [ ] T009 Implement error codes, `RunError`, `RunMetadata`, `RunResult` and one exception that carries a `RunError` in `src/resume_tailor/domain/run.py`, following `data-model.md` `RunError.code` and `data-model.md` `RunResult.status` (depends on T006, T008)
- [ ] T010 [P] Test that domain types accept the documented examples and reject unknown fields and invalid values in `tests/unit/test_domain.py`
- [ ] T011 [P] Test the import rules in plan.md in `tests/unit/test_architecture.py`: `domain` imports no other internal module, and deterministic modules never import `llm` or `workflow`
- [ ] T012 Create a synthetic profile in `examples/knowledge-base/` in the format of `contracts/knowledge-base.md`: four jobs, one of them unrelated to software, three degrees, two publications, one achievement without a result, and special characters in names and links
- [ ] T013 Create `examples/resume-tailor.yaml`, selecting one degree and disabling publications, and `examples/content.yaml` in the format of `contracts/cli.md`, covering every job in `examples/knowledge-base/` (depends on T012)

**Checkpoint**: Types and synthetic data are ready

---

## Phase 3: User Story 1 - Produce a resume from career data and prepared text (Priority: P1) 🎯 MVP

**Goal**: Turn structured career data and a content file into a checked PDF, without an LLM.

**Independent Test**: Quickstart scenario 1.

### Tests for User Story 1

> Write these first and confirm they fail

- [ ] T014 [P] [US1] Test KB loading in `tests/unit/test_kb.py`: file order, nested achievements, a stable snapshot ID that changes with content, no writes to the KB, and every KB loading error code in `docs/stage-contracts.md`
- [ ] T015 [P] [US1] Test section policies in `tests/unit/test_section_policies.py`: each mode, ordering of ongoing, undated and tied records, repeated and unknown IDs, and invalid option combinations
- [ ] T016 [P] [US1] Test assembly in `tests/unit/test_assembly.py`: each assembly invariant in `docs/domain-model.md`, each assembly error code, removal of disabled and empty sections, and years of experience with overlapping jobs
- [ ] T017 [P] [US1] Test the LaTeX renderer in `tests/unit/test_latex.py`: escaping in text and links, date formats, disabled sections absent, and identical output for identical input
- [ ] T018 [P] [US1] Test the number warning in `tests/unit/test_number_check.py`: "77%" without a source, "3" and "three", "2,000" and "2000", and calculated years accepted in the summary only
- [ ] T019 [P] [US1] Test PDF compilation in `tests/integration/test_pdf.py`: page count, overflow that still returns the PDF, invalid LaTeX, a character missing from the font, and a timeout
- [ ] T020 [P] [US1] Test the `render` command in `tests/integration/test_render_command.py`: files and exit codes in `contracts/cli.md`, all jobs present with exact facts, an unknown achievement ID, a malformed content file, a changed KB, and no network request to an LLM

### Implementation for User Story 1

- [ ] T021 [P] [US1] Implement KB loading, validation and the snapshot ID in `src/resume_tailor/kb.py`, following `contracts/knowledge-base.md`
- [ ] T022 [P] [US1] Implement section policies and job ordering in `src/resume_tailor/selection.py`, following the selection rules in `docs/domain-model.md`
- [ ] T023 [US1] Implement the Static Data Loader, years of experience and resume assembly in `src/resume_tailor/assembly.py` (depends on T021, T022)
- [ ] T024 [P] [US1] Create the `classic` template and its manifest (version, supported sections, page limit) in `src/resume_tailor/rendering/templates/classic/`
- [ ] T025 [US1] Implement escaping, date formatting and template rendering in `src/resume_tailor/rendering/latex.py` (depends on T024)
- [ ] T026 [P] [US1] Implement compilation with Tectonic, log checks and page counting in `src/resume_tailor/rendering/pdf.py`, following research.md R10
- [ ] T027 [US1] Implement the number warning and the review report in `src/resume_tailor/reports.py`, including a notice that wording is not automatically verified
- [ ] T028 [US1] Implement run folders, metadata and result files in `src/resume_tailor/runs.py`; never overwrite an earlier run, and keep completed files when a run fails
- [ ] T029 [US1] Implement configuration loading and the `render` command in `src/resume_tailor/cli.py`, following `contracts/cli.md` (depends on T023, T025, T026, T027, T028)
- [ ] T030 [US1] Run quickstart scenario 1 with `examples/content.yaml`, inspect the PDF by eye, and fix template problems in `src/resume_tailor/rendering/templates/classic/`

**Checkpoint**: The user can build a resume from their own data and wording

---

## Phase 4: User Story 2 - See how well my experience fits a job (Priority: P2)

**Goal**: Produce a fit report showing requirements, evidence and gaps.

**Independent Test**: Quickstart scenario 2.

### Tests for User Story 2

> Write these first and confirm they fail

- [ ] T031 [P] [US2] Create a fake LLM client in `tests/fakes.py` that returns prepared replies and records every request
- [ ] T032 [P] [US2] Test the LLM adapter in `tests/unit/test_llm_client.py`: request settings, truncated and invalid replies, the three-attempt limit, authentication failure without retry, timeouts, and a key that never appears in errors or logs
- [ ] T033 [US2] Test decomposition and ranking in `tests/unit/test_fit_stages.py`: label-to-priority conversion and limits, empty job descriptions, empty matches, zero scores dropped, unknown IDs rejected, splitting after truncation without skipping achievements, and coverage verdicts (depends on T031)
- [ ] T034 [US2] Test the `fit` command in `tests/integration/test_fit_command.py`: one verdict per requirement, missing requirements shown, evidence from several employers, files and exit codes in `contracts/cli.md`, and no contact detail in any request (depends on T031)

### Implementation for User Story 2

- [ ] T035 [US2] Implement the LiteLLM adapter in `src/resume_tailor/llm/client.py`, following `contracts/llm.md`
- [ ] T036 [P] [US2] Write the decomposition and ranking prompts in `src/resume_tailor/llm/prompts/`, with untrusted text delimited and an explicit empty answer for ranking (research.md R5, R6)
- [ ] T037 [US2] Implement decomposition, ranking and coverage in `src/resume_tailor/llm/stages.py` (depends on T035, T036)
- [ ] T038 [US2] Implement the fit graph in `src/resume_tailor/workflow.py`, with ranking fan-out limited by `max_concurrency` and time recorded per stage (depends on T037)
- [ ] T039 [US2] Add the fit report to `src/resume_tailor/reports.py`
- [ ] T040 [US2] Add the `fit` command to `src/resume_tailor/cli.py`, with progress on standard error (depends on T038, T039)
- [ ] T041 [P] [US2] Write three synthetic job descriptions in `examples/jobs/`: `python-backend.txt` (with an embedded instruction and one requirement without evidence), `multi-agent-ai.txt` and `ml-platform.txt`
- [ ] T042 [US2] Add an opt-in real-model test in `tests/llm/test_fit_real.py`: valid output, the embedded instruction ignored, and the planted gap reported as missing (depends on T040, T041)
- [ ] T043 [US2] List the must-haves of the three sample jobs by hand, compare them with real fit reports, and record the results in `specs/001-tailor-resume/evaluation.md`; revise the prompts in `src/resume_tailor/llm/prompts/` if fewer than 90% are found (SC-006)

**Checkpoint**: The user can judge a job before applying

---

## Phase 5: User Story 3 - Get a tailored resume in one run (Priority: P3)

**Goal**: Produce the fit report, tailored PDF and review report from one command.

**Independent Test**: Quickstart scenarios 3 and 4.

### Tests for User Story 3

> Write these first and confirm they fail

- [ ] T044 [P] [US3] Test achievement selection in `tests/unit/test_achievement_selection.py`: at least one bullet per job, overall bullets, both budget limits, a budget smaller than the number of jobs, unverified matches ignored, ties, and repeatable results
- [ ] T045 [P] [US3] Test the writing stages in `tests/unit/test_writing_stages.py`: matched requirements included, "not recorded" for a missing result, no requirements for overall bullets, title fallback, titles and skills limited to allowed values, citations assigned by code, and no contact details in requests
- [ ] T046 [P] [US3] Test the `tailor` command in `tests/integration/test_tailor_command.py`: all output files, every job present, no targeted bullet or skill based on missing or unverified evidence, a number warning, an LLM failure partway through, and a job description with no usable evidence
- [ ] T047 [P] [US3] Test correction in `tests/integration/test_edit_and_render.py`: after editing one bullet in `content.yaml`, only that text changes in `resume.tex` and no LLM request is made

### Implementation for User Story 3

- [ ] T048 [US3] Implement achievement selection in `src/resume_tailor/selection.py`, following stage 4a in `docs/stage-contracts.md`
- [ ] T049 [P] [US3] Write the title, bullet, skills, summary and headline prompts in `src/resume_tailor/llm/prompts/`, starting from the tested wording described in research.md R4
- [ ] T050 [US3] Implement the writing stages in `src/resume_tailor/llm/stages.py`, following `contracts/llm.md` (depends on T049)
- [ ] T051 [US3] Extend the graph in `src/resume_tailor/workflow.py` with selection, writing, assembly, rendering and compilation (depends on T048, T050)
- [ ] T052 [US3] Add the `tailor` command to `src/resume_tailor/cli.py` and save `content.yaml` before assembly, so generated text survives a later failure (depends on T051)
- [ ] T053 [US3] Add an opt-in real-model test in `tests/llm/test_tailor_real.py` that completes a run and checks citations and output files (depends on T052)
- [ ] T054 [US3] Run the three sample jobs, compare every bullet with its sources, and record unsupported claims, warnings and run times in `specs/001-tailor-resume/evaluation.md`; revise the prompts in `src/resume_tailor/llm/prompts/` where needed (SC-007, SC-008)

**Checkpoint**: The full workflow works end to end

---

## Phase 6: Polish & Cross-Cutting Concerns

- [ ] T055 [P] Update `README.md` with installation, setup, the three commands, how to create a real KB, and a note to check the proxy's prompt logging first
- [ ] T056 [P] Test in `tests/unit/test_error_codes.py` that every error code is raised by at least one test and has a readable message (SC-009)
- [ ] T057 Compare `docs/` with the finished behavior and correct any differences
- [ ] T058 Run every scenario in `specs/001-tailor-resume/quickstart.md` from a clean checkout, along with `uv run pytest` and `uv run ruff check`

---

## Dependencies & Execution Order

### Phase Dependencies

```text
Setup → Foundational → US1 → US2 → US3 → Polish
```

- **US1** depends only on Phase 2.
- **US2** needs T021 (KB loading) and T028–T029 (run folders and CLI) from US1. Its LLM work (T031, T032, T035, T036, T041) can start after Phase 2.
- **US3** depends on US1 and US2.
- T043 comes before US3: missed requirements would weaken everything built on them.

### Within Each Story

- Tests are written first and fail before implementation.
- Tasks that change the same file run in order: `selection.py` (T022, T048), `stages.py` (T037, T050), `workflow.py` (T038, T051), `reports.py` (T027, T039), `cli.py` (T029, T040, T052).

### Parallel Opportunities

- **Phase 2**: T004–T007 together, then T010 and T011 once T009 is done.
- **US1**: tests T014–T020 together; then T021, T022, T024 and T026.
- **US2**: T031 and T032 together; T036 and T041 alongside T035.
- **US3**: tests T044–T047 together; T048 alongside T049.
- **Real-model tasks** (T042, T043, T053, T054) should not overlap, because the model handles one request at a time.

## Parallel Example: User Story 1

```text
T014 KB loading tests in tests/unit/test_kb.py
T015 Section policy tests in tests/unit/test_section_policies.py
T016 Assembly tests in tests/unit/test_assembly.py
T017 Renderer tests in tests/unit/test_latex.py
```

## Implementation Strategy

### MVP First

1. Complete Phases 1–3 (T001–T030).
2. **Stop and validate**: build a resume from the synthetic data, then try real data. Nothing is sent to an LLM at this stage.

### Incremental Delivery

1. **US1**: build a PDF from your own data and wording.
2. **US2**: add fit reports, and confirm that requirements are found reliably.
3. **US3**: add generated wording, and review its accuracy on the sample jobs.

Commit after each task or logical group, and stop at each checkpoint to validate.
