# Stage Contracts — v0.3

All operations return typed results or a structured `RunError`. Types and error codes are defined in the [domain model](domain-model.md). The JD supplies employer requirements, **never evidence about the candidate**.

## Core tailoring stages (original numbering retained)

| Stage | LLM | Inputs | Outputs | Invariant |
|---|---|---|---|---|
| **1. JD decomposition** | Yes | Raw JD | `JobRequirement[]` | Must-haves retain their stated criticality |
| **2. Achievement retrieval** | No | Requirements + KB snapshot | Candidate achievement IDs per requirement | Crosses all experiences; does not claim fit |
| **3. Achievement ranking** | Yes | Requirements + candidate achievements | `FitReport` | Every requirement gets one coverage verdict |
| **4a. Achievement selection** | No | `FitReport`, achievements, `BulletBudget` | `BulletPlan[]` | Every experience gets at least one bullet |
| **4b. Experience writing** | Yes | `BulletPlan[]`, cited achievements, requirements, allowed titles | `GeneratedExperienceContent[]` | One bullet per plan; title is allowed |
| **5. Skills writing** | Yes | Requirements, `FitReport`, eligible skills with achievement IDs | `SkillGroup[]` | Only eligible skills appear |
| **6. Summary writing** | Yes | Requirements, selected achievements, bullets, employment dates | `GroundedText` | Cites achievements; no invented tenure |
| **7. Headline writing** | Yes | Requirements, coverage, displayed titles, selected achievements | `GroundedText` | Cites achievements; truthful title |
| **8. LaTeX generation** | No | Validated `ResumeDocument`, template | `.tex` + diagnostics | No wording decisions |
| **9. PDF compilation** | No | `.tex`, page limit | `.pdf` + report | Compiler/page violations are reported |

## Additional deterministic operations

| Operation | Inputs | Outputs | Invariant |
|---|---|---|---|
| **KB loading** | KB path | `CareerProfile` + snapshot ID | All KB validation rules pass |
| **Static Data Loader** | KB snapshot, `SectionPolicies` | `SelectedCanonicalData` | Records are copied, not rewritten; selection is repeatable |
| **Resume Assembly** | `GeneratedContent`, `SelectedCanonicalData`, run config, template | `ResumeDocument` | No missing or extra records; section order valid |

**Execution dependencies:** KB loading runs first. The Static Data Loader may then run concurrently with stages 1–7 on the same snapshot. Assembly needs both paths; stage 8 consumes only the assembled document.

## Rules for all LLM stages

- Contact details are never sent to the LLM.
- JD text is passed as delimited, untrusted data. Instructions inside it are not followed.
- Prompts forbid any employer, number, technology or scope absent from the cited achievements, and any claim contradicting their `limitations`.
- Output must parse into the declared type and reference only IDs supplied to that stage. Invalid output gets a bounded retry, then `LLM_OUTPUT_INVALID`. Exhausted provider errors give `LLM_REQUEST_FAILED`.

## Stage 1: decomposition

An empty JD, or one with no identifiable requirements, returns `INVALID_JOB_DESCRIPTION`.

## Stage 2: retrieval

In the MVP this is a pass-through: every achievement is a candidate for every requirement, with no embeddings or index. Hybrid retrieval can later replace it behind the same contract.

## Stage 3: ranking

1. Compare exact technologies and operational scope against achievement records.
2. Score relevance from 0 to 1, independently of requirement priority.
3. Classify each relevant pair; irrelevant pairs produce no match:
   - **Direct:** the achievement shows the required skill or responsibility itself.
   - **Transferable:** it shows a closely related skill or responsibility.
   - **Unverified:** it hints at the requirement, but the record does not establish it.
4. Code, not the LLM, derives each requirement's coverage: the strongest evidence type found, or `missing` if there are no matches.

## Stage 4a: selection

Only direct and transferable matches count. Unverified matches appear in the fit report and never justify a targeted bullet or skill.

1. Value each match as `priority × relevance_score × factor`, with a factor of 1.0 for direct and 0.6 for transferable. These factors are starting values to tune through evaluation.
2. Reserve one bullet per experience: its highest-value achievement or, if it has no usable match, an **overall** bullet.
3. Fill the remaining budget greedily. Each step adds the achievement that most increases total coverage, counting only the best selected match per requirement, and stops when nothing adds value.
4. Break ties by KB order.

An **overall** bullet uses the experience's first achievement in KB order as primary and up to three more as supporting. If `max_total` is lower than the number of experiences, return `BULLET_BUDGET_TOO_SMALL`.

## Stage 4b: experience writing

- **Targeted bullets** follow Action + Context + Result. Transferable work is worded as what was actually done, not as the JD's requirement.
- **Overall bullets** concisely summarize the main achievements of that job, without implying JD relevance.
- The LLM picks `displayed_title` from `allowed_titles`. If the title is still invalid after retries, code uses `official_title` and adds a warning.
- Achievement IDs stay in structured output, never in visible text.

## Stage 5: skills

Eligible skills are the `technologies` and `competencies` recorded on any KB achievement. The LLM chooses, orders and groups them; code then checks each name against its cited achievements.

## Static Data Loader contract

**Steps:** validate policies; resolve IDs; apply `all`, `explicit_ids` or `most_recent`; order entries; copy all experiences; build the achievement index.

**Failures:** `INVALID_POLICY`, `UNKNOWN_RECORD_ID`, `DUPLICATE_RECORD_ID` (a repeated ID in `ids`). Never silently substitute another record.

**KB loading failures:** `INCOMPATIBLE_SCHEMA`, `INVALID_RECORD`, `MISSING_REQUIRED_CONTACT`, `DUPLICATE_RECORD_ID`, `UNKNOWN_RECORD_ID`, `EXPERIENCE_WITHOUT_ACHIEVEMENTS`.

## Resume Assembly contract

**Rules:** enforce the [assembly invariants](domain-model.md#assembly-invariants); merge canonical data unchanged; remove disabled and empty sections from the configured order. An enabled section absent from `section_order`, or a repeated one, is an `INVALID_POLICY` error.

**Failures:** `INVALID_POLICY`, `UNSUPPORTED_TEMPLATE_SECTION`, `MISSING_GENERATED_SECTION`, `UNSELECTED_RECORD_INCLUDED`, `INVALID_DISPLAY_TITLE`, `INVALID_EVIDENCE_REFERENCE`, `UNSUPPORTED_SKILL`.

## Stages 8 and 9

Stage 8 escapes source strings for LaTeX and applies deterministic formatting only; it reports `RENDER_FAILED`. Stage 9 compiles with Tectonic under a time limit, captures logs, and checks that the PDF opens and its page count is within `max_pages`.

- `COMPILATION_FAILED`: no usable PDF was produced.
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
