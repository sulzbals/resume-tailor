# Stage Contracts — v0.3

All operations return typed results or a structured `RunError`. Types and error codes are defined in the [domain model](domain-model.md). The JD supplies employer requirements, **never evidence about the candidate**.

## Core tailoring stages (original numbering retained)

| Stage | LLM | Inputs | Outputs | Invariant |
|---|---|---|---|---|
| **1. JD decomposition** | Yes | Raw JD | `JobRequirement[]` | Must-haves retain their stated criticality |
| **2. Achievement retrieval** | No | Requirements + KB snapshot | Candidate achievement IDs per requirement | Crosses all experiences; does not claim fit |
| **3. Achievement ranking** | Yes | Requirements + candidate achievements + education | `FitReport` | Every requirement gets one coverage verdict |
| **4a. Achievement selection** | No | `FitReport`, achievements, `BulletBudget` | `BulletPlan[]` | Every experience gets at least one bullet |
| **4b. Experience writing** | Yes | Bullets: `BulletPlan[]`, cited achievements, matched requirements. Titles: requirements, allowed titles | `GeneratedExperienceContent[]` | One bullet per plan; title is allowed |
| **5. Skills writing** | Yes | Requirements, `FitReport`, eligible skills with achievement IDs | `SkillGroup[]` | Only eligible skills appear; those a requirement names always do |
| **6. Summary writing** | Yes | Requirements, selected achievements, displayed titles, calculated years of experience | `GroundedText` | Cites achievements; no invented tenure |
| **7. Headline writing** | Yes | Requirements, selected achievements, displayed titles | `GroundedText` | Cites achievements; truthful title |
| **8. LaTeX generation** | No | Validated `ResumeDocument`, template | `.tex` + diagnostics | No wording decisions |
| **9. PDF compilation** | No | `.tex`, page limit | `.pdf` + report | Compiler/page violations are reported |

## Additional deterministic operations

| Operation | Inputs | Outputs | Invariant |
|---|---|---|---|
| **KB loading** | KB path | `CareerProfile` + snapshot ID | All KB validation rules pass |
| **Static Data Loader** | KB snapshot, `SectionPolicies` | `SelectedCanonicalData` | Records are copied, not rewritten; selection is repeatable |
| **Resume Assembly** | `GeneratedContent`, `SelectedCanonicalData`, achievements (to check skills), run config, template | `ResumeDocument` | No missing or extra records; section order valid |

**Execution dependencies:** KB loading runs first. The Static Data Loader does not depend on stages 1–7; it currently runs after them, on the same snapshot. Assembly needs both paths; stage 8 consumes only the assembled document.

## Setup checks

These run before any other work. A failure stops the command without creating a run folder or calling the LLM.

| Code | Cause |
|---|---|
| `INVALID_CONFIG` | The configuration file is missing, unreadable, not valid YAML or does not match `RunConfig`, or it names an unknown template. Values in the section policies that do not match `RunConfig` return `INVALID_POLICY` instead |
| `KB_NOT_FOUND` | The configured KB folder does not exist |
| `MISSING_API_KEY` | `LITELLM_API_KEY` is not set. Checked for `tailor` and `fit` only |

Each message names the file, folder or variable to fix.

## Configuration checks before tailoring

`tailor` checks the settings that depend on the career records after KB loading and before the first LLM call, so that a mistake does not cost a full run. A failure is recorded in the run folder.

| Code | Cause |
|---|---|
| `INVALID_POLICY` | Options that do not fit the selection mode, or a `section_order` that repeats a section or leaves out an enabled one |
| `UNKNOWN_RECORD_ID`, `DUPLICATE_RECORD_ID` | `ids` names a record that is not in the KB, or repeats one |
| `BULLET_BUDGET_TOO_SMALL` | `bullets.max_total` is lower than the number of jobs |

The same rules apply again where the settings are used, which covers render mode. `fit` ignores these settings. Whether the template supports each section is checked only at assembly, because empty sections are left out.

## Rules for all LLM stages

- Contact details are never sent to the LLM.
- No writing stage receives the raw JD. Bullet writing receives the requirements matched to its achievements; the title, skills, summary and headline stages receive all requirements ([ADR-004](decisions/004-llm-access-and-job-aware-writing.md)).
- JD text is passed as delimited, untrusted data. Instructions inside it are not followed.
- Prompts forbid any employer, number, technology or scope absent from the cited achievements.
- Output must parse into the declared type and reference only IDs supplied to that stage. Invalid output gets a bounded retry that includes the validation error, then `LLM_OUTPUT_INVALID`. Exhausted provider errors give `LLM_REQUEST_FAILED`.

## Stage 1: decomposition

A missing, unreadable or empty JD, or one with no identifiable requirements, returns `INVALID_JOB_DESCRIPTION`.

The LLM labels each requirement's importance. Code converts critical, high, medium and low to priority 5, 4, 3 and 1, then keeps must-haves at 4 or above and nice-to-haves at 2 or below.

## Stage 2: retrieval

In the MVP this is a pass-through: every achievement is a candidate for every requirement, with no embeddings or index. Hybrid retrieval can later replace it behind the same contract.

## Stage 3: ranking

1. Compare the subject of the requirement with the achievement records. A recorded skill counts as a match, whatever years, scale or quality the job asks for. Subjective wording ("strong", "that users depend on") is left out during decomposition; measurable levels ("5+ years", "C1") are kept in `expected_depth`, which the fit report shows but ranking does not receive.
2. Score relevance from 0 to 1, independently of requirement priority.
3. Classify each relevant pair; irrelevant pairs produce no match:
   - **Direct:** the achievement shows the required skill or responsibility itself, or lists it as a technology or competency.
   - **Transferable:** it shows a closely related skill or responsibility.
   - **Unverified:** it only hints at the subject, without naming or showing it.
4. Compare education records with all requirements in one separate call. Education supports only a requirement for a degree, field of study or certificate, never a skill or work experience. It counts in the fit report; bullets, skills, summary and headline still cite achievements only.
5. Code, not the LLM, derives each requirement's coverage: the strongest evidence type found, or `missing` if there are no matches.

## Stage 4a: selection

Only direct and transferable achievement matches count; education matches are ignored here. Unverified matches appear in the fit report and never justify a targeted bullet. Skills follow their own rule (Stage 5).

1. Value each match as `priority × relevance_score × factor`, with a factor of 1.0 for direct and 0.6 for transferable. These factors are starting values to tune through evaluation.
2. Reserve one bullet per experience: the achievement whose matches have the highest total value or, if it has no usable match, an **overall** bullet.
3. Fill the remaining budget greedily. Each step adds the achievement that most increases total coverage, counting only the best selected match per requirement, and stops when nothing adds value.
4. Break ties by KB order. Within an experience, bullets appear in the order they were selected.

An **overall** bullet uses the experience's first achievement in KB order as primary and up to three more as supporting. If `max_total` is lower than the number of experiences, return `BULLET_BUDGET_TOO_SMALL`.

## Stage 4b: experience writing

- **Targeted bullets** follow Action + Context + Result. They lead with what matters for the matched requirements. For transferable work, they state what was actually done and may draw an explicit parallel to the requirement. If no result is recorded, none is stated.
- **Overall bullets** concisely summarize the main achievements of that job, without implying JD relevance.
- The LLM picks `displayed_title` from `allowed_titles` in a separate call, skipped when there is only one. If the title is still invalid after retries, code uses `official_title` and adds a warning.
- Achievement IDs stay in structured output, never in visible text. Code rejects a text that contains one.
- Writing stages never receive a requirement's `expected_depth`, so that a requested level cannot be written as a fact.

## Stage 5: skills

Eligible skills are the `technologies` and `competencies` recorded on any KB achievement. The LLM chooses, orders and groups them; code rejects unknown names and attaches the achievement IDs.

The user's records decide, not the match verdict: a recorded skill that a requirement names is always included. Code finds these names in the requirement's `description` and `technologies` (whole words, ignoring case) and appends any the LLM left out to the last group, or to a group named "Skills" if there is none. A skill that is not recorded is never added, even if the job asks for it.

If a skill is recorded with different capitals, the first spelling in KB order is used.

Render mode checks that each name is recorded, with the same spelling, on every achievement cited for it.

## Stages 6 and 7: summary and headline

Both receive the achievements that have a targeted bullet or, if there are none, all achievements that the bullets cite. If no achievement is usable for any requirement, the run adds a warning that the resume is not tailored.

## Static Data Loader contract

**Steps:** validate policies; resolve IDs; apply `all`, `explicit_ids` or `most_recent`; order entries; copy all experiences; build the achievement index.

**Failures:** `INVALID_POLICY`, `UNKNOWN_RECORD_ID`, `DUPLICATE_RECORD_ID` (a repeated ID in `ids`). Never silently substitute another record.

**KB loading failures:** `INCOMPATIBLE_SCHEMA`, `INVALID_RECORD`, `MISSING_REQUIRED_CONTACT`, `DUPLICATE_RECORD_ID`, `UNKNOWN_RECORD_ID`, `EXPERIENCE_WITHOUT_ACHIEVEMENTS`.

## Resume Assembly contract

**Rules:** enforce the [assembly invariants](domain-model.md#assembly-invariants); merge canonical data unchanged; remove disabled and empty sections from the configured order. An enabled section absent from `section_order`, or a repeated one, is an `INVALID_POLICY` error.

**Failures:** `INVALID_POLICY`, `UNSUPPORTED_TEMPLATE_SECTION`, `MISSING_GENERATED_SECTION`, `UNSELECTED_RECORD_INCLUDED`, `DUPLICATE_RECORD_ID` (a job described twice), `INVALID_DISPLAY_TITLE`, `INVALID_EVIDENCE_REFERENCE`, `UNSUPPORTED_SKILL`.

## Stages 8 and 9

Stage 8 escapes source strings for LaTeX and applies deterministic formatting only; it reports `RENDER_FAILED`. Stage 9 compiles with Tectonic under a time limit, captures logs, and checks that the PDF opens and its page count is within `max_pages`.

- `COMPILATION_FAILED`: no usable PDF was produced, or the font lacks a character used in the text.
- `LAYOUT_CONSTRAINT_VIOLATION`: the PDF exceeds the page limit. It is still returned, but the run is marked failed.

Content is never dropped or rewritten automatically to fit.

## Run modes

| Mode | Runs | LLM |
|---|---|---|
| **Tailor** | All stages | Yes |
| **Fit report only** | KB loading and stages 1–3 | Yes |
| **Render** | KB loading, Static Data Loader, assembly and stages 8–9, using a content file | No |

A tailoring run saves its `GeneratedContent` as an editable file. The user can correct the wording and use render mode to rebuild the PDF, with all assembly checks applied again. Hand-written content uses the same format. An unreadable or malformed file returns `INVALID_CONTENT_FILE`. If the KB snapshot has changed since the content was generated, rendering continues with a warning.

## Run report

Every run returns a `RunResult`. When a document was assembled, the CLI also writes a review report showing each bullet, summary and headline beside the text of its cited achievements, so the user can check the wording.

**Number warning:** code compares each number written in digits in a bullet, summary or headline with its cited achievements, ignoring thousands separators and treating number words up to twelve as digits. The calculated years of experience are also accepted in the summary. A number without a source is added to `RunResult.warnings` and marked in the review report; it never fails the run. The check also runs in render mode.
