# Stage Contracts — v0.2

All operations return typed results or explicit structured errors. The JD supplies employer requirements, **never evidence about the candidate**.

## Core tailoring stages (original numbering retained)

| Stage | Inputs | Outputs | Invariant |
|---|---|---|---|
| **1. JD decomposition** | Raw JD | `JobRequirement[]` | Must-haves retain their stated criticality |
| **2. Achievement retrieval** | Requirements + KB/index | Candidate achievement IDs per requirement | Retrieval crosses experiences and does not claim fit |
| **3. Achievement ranking** | Requirements + canonical achievement records | Ranked `EvidenceMatch[]` + fit report | Direct, transferable, unverified, missing are distinct |
| **4. Experience writing** | Ranked evidence, allowed titles, budgets | `GeneratedExperienceContent[]` | One primary achievement per bullet; title is allowed |
| **5. Skills writing** | JD + evidence + selected experiences | Supported grouped skills | No unsupported JD keywords introduced |
| **6. Summary writing** | Selected generated content + JD | Summary string | Claims grounded; no invented tenure |
| **7. Headline writing** | JD priorities + resume coverage | Headline string | Supported competencies; truthful title |
| **8. LaTeX generation** | Validated `ResumeDocument`, template | `.tex` + template diagnostics | No wording decisions or LLM calls |
| **9. PDF compilation** | `.tex`, page limits | `.pdf` + report | Compiler/page violations are reported |

## Additional deterministic operations

| Operation | Inputs | Outputs | Invariant |
|---|---|---|---|
| **Static Data Loader** | Canonical KB snapshot; `ResumeSelectionPolicy` | `SelectedCanonicalData` (contact, selected education/publications, canonical experience fields) | IDs resolve; records are copied, not rewritten; selections deterministic |
| **Resume Assembly** | `GeneratedContent`, `SelectedCanonicalData`, template/policy | Validated `ResumeDocument` | No missing/extra selections, canonical identity preserved, section order valid |

**Execution dependencies:** Static loading may run concurrently with 1–7 using the same pinned KB snapshot. Assembly runs after stages 4–7 and static loading; stage 8 consumes the assembled document, not partial generation output.

## Stage 3: ranking

1. Evaluate exact technologies and operational scope against canonical records.
2. Assess semantic relevance independently from requirement importance.
3. Classify evidence as direct, transferable, unverified or missing.
4. Return a requirement-level coverage verdict and evidence IDs; do not infer absent experience.

## Stage 4: selection and writing

- Choose a nonredundant portfolio of achievements maximizing weighted requirement coverage within section budgets.
- Generate one Action + Context + Result bullet per primary achievement.
- Keep proof IDs in structured output, not visible resume text.
- Return `experience_id` and an allowed `displayed_title`; canonical employer/location/dates are filled only during assembly.

## Static Data Loader contract

**Goal:** Populate resume-eligible canonical fields without an LLM.

**Inputs:** `kb_snapshot_id`, canonical `CareerProfile`, selection policy, requested section flags.

**Steps:** Validate contact/education/publication/experience records; resolve IDs; apply `all`, `explicit_ids` or `most_recent`; order selected entries; return copies including stable IDs.

**Failures:** `UNKNOWN_RECORD_ID`, `DUPLICATE_RECORD_ID`, `INVALID_POLICY`, `MISSING_REQUIRED_CONTACT`, `INCOMPATIBLE_SCHEMA`. Never silently substitute another degree or publication.

## Resume Assembly contract

**Goal:** Merge generated and canonical data into a single renderer-ready document.

**Inputs:** `GeneratedContent`, `SelectedCanonicalData`, `ResumeSelectionPolicy`, `template_id`.

**Rules:** Confirm every experience references an allowed title and canonical dates/employer; confirm bullet evidence IDs; merge contact/education/publications unchanged; apply section order and template capabilities; validate fields.

**Failures:** `UNSUPPORTED_TEMPLATE_SECTION`, `UNSELECTED_RECORD_INCLUDED`, `INVALID_DISPLAY_TITLE`, `MISSING_GENERATED_SECTION`, `INVALID_EVIDENCE_REFERENCE`.

## Stages 8 and 9

Stage 8 escapes source strings for LaTeX and applies deterministic formatting only, including configured date/citation styles. Stage 9 compiles with bounded execution, captures logs, checks PDF existence/readability and page count; reports `LAYOUT_CONSTRAINT_VIOLATION` when applicable. No automatic content rewriting in v1.
