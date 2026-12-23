# ADR-001: Evidence-first resume tailoring

**Status:** Proposed  
**Date:** 2026-12-19

## Context

Naive resume tailoring often copies keywords or rewrites existing resume bullets before assessing the candidate's factual match to the JD. It can misrepresent transferable work as direct experience and lose useful facts that are absent from the current CV.

## Decision

The engine will first decompose the JD, retrieve and rank **canonical achievements**, then select achievements for experience sections. Skills, summary and headline will be generated only after the evidence set is established. Every generated experience bullet must reference at least one canonical achievement ID, with one designated primary record.

## Alternatives considered

1. **Direct JD-to-resume prompting:** Fast but weak provenance and difficult to test.
2. **RAG over previous resumes:** Easy to set up but favors previously selected or distorted wording over complete career evidence.
3. **Evidence-first structured pipeline:** Higher design cost, stronger traceability and component-level evaluation.

## Consequences

- Requires a curated knowledge base and stable data contracts.
- Enables independent evaluation of retrieval, ranking and generation.
- Missing qualifications remain explicit rather than being filled by synonyms.
- Supports future HITL review and MCP access without changing the fact model.

## Revisit when

There is reliable evidence that simpler prompting reaches equivalent factual accuracy, coverage and controllability at lower cost.
