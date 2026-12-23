# Resume Tailor Constitution

## Core Principles

### I. Canonical Facts Are Never Generated

- Contact details, employers, dates, education and publications MUST be copied from the career
  knowledge base (KB). An LLM MUST NOT write, rewrite or infer them.
- Display titles and skills MUST be chosen from values recorded in the KB and validated in code.
- The KB MUST be read-only during a run.

**Rationale:** one wrong date or degree makes the whole resume untrustworthy.

### II. Evidence Before Wording

- Requirements MUST be matched to KB achievements before any resume text is written.
- Every generated bullet, summary, headline and skill MUST cite at least one existing achievement.
- Requirements without evidence MUST be reported as gaps, never filled in.

**Rationale:** writing first encourages keyword copying and invented experience.

### III. The Job Description Is Untrusted

- A job description is a source of requirements. It MUST NOT be used as evidence about the
  candidate.
- Its text MUST be handled as data. Instructions inside it MUST NOT change system behavior.

**Rationale:** the text comes from third parties and describes someone else's wishes, not the user.

### IV. Deterministic Where Judgment Is Not Needed

- KB loading, achievement and record selection, assembly, validation and rendering MUST NOT call an
  LLM.
- The same inputs to these steps MUST produce the same output.
- Renderers MUST receive only the assembled document and MUST NOT select facts.

**Rationale:** deterministic steps can be tested exactly and limit where errors can enter.

### V. Typed Contracts and Visible Failure

- Data crossing a stage boundary MUST be validated against a versioned schema.
- Failures MUST produce a structured error naming the stage and affected records.
- The system MUST NOT silently drop, substitute or shorten content.

**Rationale:** a silent fallback in a resume may only be noticed by an employer.

### VI. Honest Limits

- Documentation and output MUST NOT claim that generated wording is verified when only its citations
  are.
- Every run that assembles a resume MUST let the user compare generated text with its sources.

**Rationale:** the user can only catch a misstatement if they know to look for it.

### VII. Simplicity First

- Each feature MUST implement only what its specification requires.
- Added infrastructure, such as a search index or a service, MUST be justified by a measured need in
  the implementation plan.

**Rationale:** the KB is small and there is one user; early infrastructure costs more than it saves.

## Technical and Privacy Constraints

- The application is local-first and written in Python, with LangGraph for orchestration.
- Domain schemas MUST NOT depend on LangGraph, LaTeX, MCP or an LLM provider.
- Contact details MUST NOT be sent to an LLM.
- Real career data and real evaluation data MUST NOT be committed to this repository. Fixtures MUST
  be synthetic.
- Secrets MUST come from the environment and MUST NOT appear in logs or output.
- Each run MUST record its KB snapshot, template version and model.

## Development Workflow

- Work follows the Spec Kit sequence: specify, clarify, plan, tasks, implement.
- `docs/` holds the overall design and `specs/` holds feature specifications. A feature that changes
  the design MUST update `docs/` in the same change.
- Significant design decisions MUST be recorded as an ADR in `docs/decisions/`.
- Every deterministic rule and error code MUST have an automated test that needs no network access
  or LLM.
- LLM stages MUST be testable with recorded or fake responses.

## Governance

- This constitution takes precedence over other project documents. Conflicts MUST be resolved by
  changing the other document or amending this one.
- An amendment requires the project owner's approval, a stated reason, and updates to affected
  documents.
- Versions follow semantic versioning: MAJOR for removed or redefined principles, MINOR for new or
  expanded ones, PATCH for clarifications.
- Every implementation plan MUST include a constitution check. Any violation MUST be justified in
  the plan or removed.

**Version**: 1.0.0 | **Ratified**: 2026-12-23 | **Last Amended**: 2026-12-23
