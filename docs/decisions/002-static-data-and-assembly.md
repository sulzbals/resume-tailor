# ADR-002: Separate canonical data loading and deterministic resume assembly

**Status:** Accepted  
**Date:** 2026-12-21

## Context

Not every resume field requires generation. Contact details, academic credentials, publication metadata and employment dates are authoritative facts in the external career KB. An LLM should not paraphrase these fields. Some education and publication records still need to be included or omitted for a target template.

## Decision

1. Model resume content as **canonical fields**, **selected canonical records**, and **generated text**.
2. Introduce a deterministic **Static Data Loader** to resolve and select canonical data from a pinned KB version, under explicit selection policies.
3. Introduce a deterministic **Resume Assembler** to merge the loaded records with evidence-grounded generated sections and produce a fully validated `ResumeDocument`.
4. Keep LaTeX rendering and compilation separate from both the LangGraph text generation and static selection logic.
5. Treat experience entries as mixed: canonical employer/date/location, selected permitted title, generated evidence-grounded bullets.

## Alternatives

- **LLM generates entire document:** Convenient but risks fabricated dates, degrees, authors, contact data and incorrect inclusion.
- **Template directly queries KB:** Easy initially but couples renderers to personal data shape and selection logic.
- **Deterministic loader + assembler (chosen):** More explicit contracts, better tests and multiple-renderer compatibility.

## Consequences

- More data models and validation boundaries.
- Canonical data is not copied into prompts solely to render static fields.
- A change to education inclusion policy does not logically require rerunning LLM writing stages, although v1 does not persist intermediate results to exploit this.
- Templates receive the same complete renderer-ready document, enabling later PDF, HTML or DOCX renderers.
- Missing IDs and conflicting canonical data fail visibly.

## Revisit when

Multiple templates or internationalized credential/publication formatting create selection requirements that are too complex for the initial policies.
