# Product Specification — v0.3

## Problem

Existing resumes omit relevant evidence, while direct JD-to-resume prompts often overfit to keyword lists or invent competencies. The engine first evaluates actual fit, then selects and writes supported content. Some resume sections, however, are **canonical data**, not generated prose.

## Goal

Given a job description, a versioned external career knowledge base and rendering constraints, produce a factual, JD-targeted resume containing both generated sections and deterministically loaded profile sections, plus a PDF or actionable error report.

## Actors and inputs

- **Caller:** CLI or later an external assistant through MCP.
- **JD input:** raw text, treated as untrusted, plus a page limit. V1 output is English only.
- **Career knowledge base (external):** identity/contact data, experience metadata, achievements, education, publications; independently versioned.
- **Template:** LaTeX template ID with supported sections and layout constraints.
- **Selection policy:** enabled sections, ordering, explicit record IDs or deterministic selection rules for education and publications.

## Content classes

1. **Canonical fields:** contact details, organization/institution names, degrees, dates, publication citations/DOIs, employer and employment dates. Copied as data and formatted; not paraphrased by an LLM.
2. **Selected canonical data:** inclusion/exclusion of education and publications; policy-driven and repeatable given identical inputs. All experiences are included.
3. **Constrained model choices:** display titles and included skills, picked by the LLM from values in the KB and validated in code.
4. **Generated text:** headline, summary, skills grouping and experience bullets, citing the achievements they are based on.

An `ExperienceSection` combines canonical employment facts, a permitted title and generated bullets. An included skill must be recorded as a technology or competency on a cited achievement; grouping is not proof of possession.

## Functional requirements

1. Decompose the JD into distinct prioritized requirements, including depth and must-have classification.
2. Consider achievements **across all employers** for each requirement.
3. Rank requirement/achievement pairs, compare education with the requirements, and report direct, transferable, unverified and missing evidence.
4. Select an achievement portfolio in code under a bullet budget and generate one bullet per selected primary achievement. Every experience gets at least one bullet; a job without usable evidence gets one concise bullet on its overall achievements.
5. Generate supported skill groups, summary and headline using JD priorities and selected evidence.
6. Load canonical contact/education/publication/experience metadata separately from generated content.
7. Apply deterministic section-inclusion and record-selection policies (e.g. include bachelor's only; omit publications), respecting explicit IDs and template capabilities.
8. Assemble a complete, validated `ResumeDocument` from the generated and selected canonical data.
9. Render `.tex` deterministically from that document; compile `.pdf` and verify page/compilation constraints.
10. Return a fit analysis and a report showing generated text beside its source achievements, plus structured diagnostics on failure.
11. Save generated content in an editable file, and rebuild the PDF from it without an LLM, repeating all assembly checks.

## MVP scope

The first version covers the full path from JD to PDF through a CLI, with these limits:

- No embeddings or index: every achievement goes to ranking.
- One LaTeX template.
- A synthetic career profile for development and tests. The MVP defines the KB format; real data is added afterwards.
- MCP, hybrid retrieval and the evaluation runner are deferred.

## V1 defaults

- One page by default, two at most. On overflow, the PDF is returned with diagnostics and the run is marked failed.
- Contact is enabled by default and requires name, email and location; education/publications are configurable.
- For static records, `explicit_ids`, `all`, or `most_recent` are supported deterministic selection strategies. There is **no implicit model-based relevance ranking** for education/publications in v1. Comparing education with the requirements affects the fit report, never which records the resume shows.
- Canonical fields are displayed using safe formatting and escaping, in one English date and citation style.
- Contact details are never sent to the LLM.
- No human-in-the-loop approval or automatic draft-revision loops.

## Non-goals for v1

- Human-in-the-loop per-section approvals; web UI; automated job searching or applying.
- Writing back modified generated text into the canonical knowledge base.
- LLM-based authoring or inference of degree/publication/contact facts.
- Automatic rewriting to fix LaTeX overflow; ATS score prediction.

## Safety and correctness

- Never invent employers, titles, dates, qualifications, publications, metrics, stack or production scope.
- A JD is a source of requirements, not a source of candidate facts.
- A display title must be selected from an approved title list.
- Exact canonical values must survive assembly and rendering, except for explicitly defined display formatting (e.g. date labels, LaTeX escaping).
- Unsupported claims are forbidden in prompts and measured offline. At runtime, code checks that cited achievements exist and warns about numbers missing from them, so the user should review the wording before sending.
- Missing referenced static-record IDs and duplicate/conflicting records fail validation instead of being silently substituted.
- Template sections and order must follow the configured policy; disabled sections may not leak into output.

## Acceptance criteria

- Each experience bullet resolves to a real primary achievement ID from the same job; headline, summary and skills also cite real achievements.
- Every KB experience appears with at least one bullet.
- Every included education/publication/contact record resolves to external canonical data.
- Exact selected records appear once and in specified order, with no invented citations or qualifications.
- Given identical validated `ResumeDocument` + template version, render `.tex` output is byte-identical.
- Compile success, page count, missing mandatory fields and unsupported template sections produce explicit diagnostics.
- Fit analysis retains unsupported requirements even if corresponding skills are omitted from resume.

## Open questions

Outside the MVP:

- Certifications, spoken languages and skills not tied to an achievement have no place in the KB schema yet.
