# Product Specification — v0.2

## Problem

Existing resumes omit relevant evidence, while direct JD-to-resume prompts often overfit to keyword lists or invent competencies. The engine first evaluates actual fit, then selects and writes supported content. Some resume sections, however, are **canonical data**, not generated prose.

## Goal

Given a job description, a versioned external career knowledge base and rendering constraints, produce a factual, JD-targeted resume containing both generated sections and deterministically loaded profile sections, plus a PDF or actionable error report.

## Actors and inputs

- **Caller:** CLI or later an external assistant through MCP.
- **JD input:** raw text, treated as untrusted, plus target language and layout constraints.
- **Career knowledge base (external):** identity/contact data, experience metadata, achievements, education, publications; independently versioned.
- **Template:** LaTeX template ID with supported sections and layout constraints.
- **Selection policy:** enabled sections, ordering, explicit record IDs or deterministic selection rules.

## Content classes

1. **Canonical fields:** contact details, organization/institution names, degrees, dates, publication citations/DOIs, employer and employment dates. Copied as data and formatted; not paraphrased by an LLM.
2. **Selected canonical data:** inclusion/exclusion of education, publications and experiences; permitted display titles; policy-driven and repeatable given identical inputs.
3. **Generated text:** headline, summary, skills grouping and experience bullets, grounded in ranked factual evidence.

An `ExperienceSection` combines canonical employment facts, a permitted title and generated bullets. Skills may be chosen/ranked with model assistance, but an included skill must be substantiated by canonical evidence; formatting/grouping is not proof of possession.

## Functional requirements

1. Decompose the JD into distinct prioritized requirements, including depth and must-have classification.
2. Retrieve achievements **across all employers** for each requirement.
3. Rank requirement/achievement pairs and report direct, transferable, unverified and missing evidence.
4. Select achievement portfolio under budgets and generate one bullet per selected primary achievement.
5. Generate supported skill groups, summary and headline using JD priorities and selected evidence.
6. Load canonical contact/education/publication/experience metadata separately from generated content.
7. Apply deterministic section-inclusion and record-selection policies (e.g. include bachelor's only; omit publications), respecting explicit IDs and template capabilities.
8. Assemble a complete, validated `ResumeDocument` from the generated and selected canonical data.
9. Render `.tex` deterministically from that document; compile `.pdf` and verify page/compilation constraints.
10. Return a fit analysis and provenance trace, plus structured diagnostics on failure.

## V1 defaults

- One- or two-page LaTeX output, if layout permits; explicit overflow diagnostics otherwise.
- Contact is enabled by default; education/publications are configurable.
- For static records, `explicit_ids`, `all`, or `most_recent` are supported deterministic selection strategies. There is **no implicit model-based relevance ranking** for education/publications in v1.
- Canonical fields are displayed using safe formatting and escaping, with optional locale/date formatting.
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
- Missing referenced static-record IDs and duplicate/conflicting records fail validation instead of being silently substituted.
- Template sections and order must follow the configured policy; disabled sections may not leak into output.

## Acceptance criteria

- Each experience bullet resolves to a real primary achievement ID; named claims are supported.
- Every included education/publication/contact record resolves to external canonical data.
- Exact selected records appear once and in specified order, with no invented citations or qualifications.
- Given identical validated `ResumeDocument` + template version, render output is byte-identical where feasible.
- Compile success, page count, missing mandatory fields and unsupported template sections produce explicit diagnostics.
- Fit analysis retains unsupported requirements even if corresponding skills are omitted from resume.

## Open questions

- What are the minimum mandatory contact fields for each template?
- Should v1 support multiple locale-specific citation and date formatting rules?
- How should selection policies handle multiple degrees with identical completion dates?
- Do templates support separate education/publication layout budgets or just a total page budget?
