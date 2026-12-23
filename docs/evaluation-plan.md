# Evaluation Plan — v0.2

**Realistic evaluation datasets live outside the application repository.** This repository owns evaluation code and synthetic unit/integration fixtures only.

## Evaluation layers

| Layer | Evaluation unit | Metric / diagnostic |
|---|---|---|
| JD decomposition | Requirements | Precision/recall against annotated must-haves; priority agreement |
| Achievement retrieval | Requirement × achievement | Recall@k; Precision@k |
| Evidence ranking | Ranked list per requirement | nDCG@k; direct vs transferable classification agreement |
| Achievement selection | Portfolio | Weighted coverage, redundancy, evidence quality |
| Text generation | Section / claim | Unsupported claim count, provenance resolution, clarity and concision |
| **Static record loading** | Selected records | Exact ID and value preservation, ordering, selection-policy compliance |
| **Resume assembly** | Complete document | Required sections, section order, no duplicated/omitted selected records |
| LaTeX rendering | Source text | Deterministic output, escape safety, citation/date formatting fidelity |
| PDF compilation | PDF | Compilation success, page count, overflow, legibility check |

## Deterministic test cases to add

1. **Only bachelor's enabled:** With 3 education records, selecting `edu-ufpr-bsc` includes exactly that item; no other education appears.
2. **Publications disabled:** Canonical publications remain in the KB but don't appear in `ResumeDocument` or `.tex`.
3. **Contact fidelity:** Name/email/links are copied exactly as values; renderer escapes special characters without altering displayed content.
4. **Unknown static ID:** Referring to an absent publication or degree raises `UNKNOWN_RECORD_ID`.
5. **Duplicate selection:** Duplicate static IDs are rejected or deduplicated by an explicitly documented policy, not silently replicated.
6. **Immutable experience metadata:** Generated experience content cannot overwrite canonical employer, location or dates.
7. **Allowed title check:** A display title not listed in `allowed_titles` is rejected.
8. **Stable rendering:** Same `ResumeDocument`, template version and locale produce identical `.tex`.
9. **Template constraints:** An unsupported section, invalid order, or overflow returns a useful failure.
10. **LaTeX-safe strings:** Symbols in names, URLs, thesis titles and DOI values are escaped correctly and shown faithfully in the output.

## Evaluation fixtures

- Synthetic KB profiles and deterministic policy tests: `tests/` in application repository.
- Real job descriptions, annotated matches and evaluation baselines: `../resume-tailor-evals/`.
- Dataset manifest pins an exact external KB commit/schema version and reference template version where relevant.

## Labeling guidance

Annotate each requirement–achievement match independently as direct, transferable, unverified or irrelevant. Requirement criticality is separate from match strength. Do not mark a skill as supported merely because an embedding retrieves a similar record.

## Starter experiment

Use three contrasting JDs (Python Backend, Multi-Agent AI, ML Platform), a small manually reviewed career KB, and explicit expected requirements/matches. Check retrieval/ranking first; then selected bullet provenance; finally deterministic inclusion of contact, education and publications under different section policies.

## Quality gates

Do not accept generated outputs with invalid achievement IDs or unsupported claims. Do not accept assembled output with missing mandatory contact data, missing/extra selected records, changed canonical values, invalid titles or unsupported template sections. Report PDF layout overflow; do not silently omit facts to satisfy the page limit.
