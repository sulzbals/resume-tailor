# Evaluation Plan — v0.3

**Realistic evaluation datasets live outside the application repository.** This repository owns evaluation code and synthetic unit/integration fixtures only. The MVP includes the deterministic tests below; the evaluation runner and external dataset follow later.

## Evaluation layers

| Layer | Evaluation unit | Metric / diagnostic |
|---|---|---|
| JD decomposition | Requirements | Precision/recall against annotated must-haves; priority agreement |
| Achievement retrieval | Requirement × achievement | Recall@k; Precision@k (once retrieval is more than a pass-through) |
| Evidence ranking | Ranked list per requirement | nDCG@k; direct vs transferable classification agreement |
| Achievement selection | Portfolio | Weighted coverage, redundancy, evidence quality |
| Text generation | Section / claim | Unsupported claim count (offline only), provenance resolution, clarity and concision |
| **Static record loading** | Selected records | Exact ID and value preservation, ordering, selection-policy compliance |
| **Resume assembly** | Complete document | Required sections, section order, no duplicated/omitted selected records |
| LaTeX rendering | Source text | Deterministic output, escape safety, citation/date formatting fidelity |
| PDF compilation | PDF | Compilation success, page count, overflow |

## Deterministic test cases

These run with `uv run pytest`, without the real model.

1. **Only bachelor's enabled:** With 3 education records, selecting `edu-ufpr-bsc` includes exactly that item; no other education appears.
2. **Publications disabled:** Canonical publications remain in the KB but don't appear in `ResumeDocument` or `.tex`.
3. **Contact fidelity:** Name/email/links are copied exactly as values; renderer escapes special characters without altering displayed content.
4. **Unknown static ID:** Referring to an absent publication or degree raises `UNKNOWN_RECORD_ID`.
5. **Duplicate selection:** A repeated ID in the KB or in a policy raises `DUPLICATE_RECORD_ID`.
6. **Immutable experience metadata:** Generated experience content cannot overwrite canonical employer, location or dates.
7. **Allowed title check:** A display title not listed in `allowed_titles` is rejected.
8. **Stable rendering:** Same `ResumeDocument`, template version and locale produce identical `.tex`.
9. **Template constraints:** An unsupported section or invalid order returns a useful failure. Overflow returns the PDF, a `LAYOUT_CONSTRAINT_VIOLATION` error and a failed status.
10. **LaTeX-safe strings:** Symbols in names, URLs, thesis titles and DOI values are escaped correctly and shown faithfully in the output.
11. **Overall bullet:** A job with no direct or transferable match still appears, with one `overall` bullet citing only its own achievements.
12. **Job without achievements:** Loading the KB raises `EXPERIENCE_WITHOUT_ACHIEVEMENTS`.
13. **Evidence references:** An unknown achievement ID, or one from another job, raises `INVALID_EVIDENCE_REFERENCE`.
14. **Skill check:** A skill not recorded on its cited achievements raises `UNSUPPORTED_SKILL`.
15. **Repeatable selection:** The same fit report and budget always produce the same bullet plans.
16. **Edited content:** Re-rendering an edited content file makes no LLM request, changes only the edited text and repeats all assembly checks.
17. **Contact privacy:** No contact value appears in any LLM request.
18. **Missing result:** For an achievement without a result, the writing request says that none is recorded.
19. **Number warning:** A number absent from the cited achievements gives a warning and a review mark, and the run succeeds. "3" matches "three", and "2,000" matches "2000".
20. **Missing characters:** A character the font lacks raises `COMPILATION_FAILED`.

## Evaluation fixtures

- Synthetic KB profiles and deterministic policy tests: `tests/` in application repository.
- Real job descriptions, annotated matches and evaluation baselines: `../resume-tailor-evals/`.
- Dataset manifest pins an exact external KB commit/schema version and reference template version where relevant.

## Labeling guidance

Annotate each requirement–achievement match independently as direct, transferable, unverified or irrelevant. "Irrelevant" describes a pair and corresponds to no match in engine output. "Missing" describes a requirement for which no match exists. Requirement criticality is separate from match strength. Do not mark a skill as supported merely because an embedding retrieves a similar record.

## Starter experiment

Use three contrasting JDs (Python Backend, Multi-Agent AI, ML Platform), a small manually reviewed career KB, and explicit expected requirements/matches. Check retrieval/ranking first; then selected bullet provenance; finally deterministic inclusion of contact, education and publications under different section policies.

## Quality gates

Runtime checks reject generated outputs with invalid achievement IDs. Apart from the number warning, unsupported claims are not detected at runtime; they are counted in offline evaluation and manual review, where any occurrence fails the evaluated output. Do not accept assembled output with missing mandatory contact data, missing/extra selected records, changed canonical values, invalid titles or unsupported template sections. Report PDF layout overflow; do not silently omit facts to satisfy the page limit.
