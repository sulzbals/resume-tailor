# ADR-003: MVP scope, experience inclusion and grounding checks

**Status:** Accepted  
**Date:** 2026-12-23

## Context

The v0.2 documents disagreed on who selects experiences, and required that no unsupported claim reach the resume without saying which stage checks it. The career knowledge base does not exist yet, and the first version needs a scope small enough for a single specification.

## Decision

1. **Scope:** the MVP runs end to end, from JD to PDF, through a CLI. It has no embeddings or index: every achievement goes to ranking. Hybrid retrieval, MCP and the evaluation runner come later.
2. **Experiences:** every KB experience appears with at least one bullet. A job with no usable evidence for the JD gets one concise bullet on its overall achievements.
3. **Grounding:** at runtime, code checks that cited achievement IDs exist and belong to the right experience. It does not block prose with unsupported numbers, technologies or scope. Numbers absent from the cited achievements produce a warning only.
4. **Knowledge base:** the MVP defines the format and is built and tested with a synthetic profile.

## Alternatives considered

- **Omit jobs without relevant evidence:** saves space but leaves gaps in the timeline.
- **Show such jobs without bullets:** keeps the timeline but leaves empty entries.
- **Fail the run on unsupported numbers or technologies:** stricter, but adds matching rules to maintain and could block valid resumes. A number warning was added after testing produced an invented metric.
- **LLM judge:** catches subtler overstatement, but adds cost, latency and variable results.

## Consequences

- **A bullet can cite a real achievement and still misstate it.** Prompt rules reduce this risk but do not remove it. The run report therefore shows generated text beside its source, and the user should review it before sending a resume. Wording can be corrected in the saved content file and re-rendered without the LLM.
- Unsupported claims are measured offline, not blocked at runtime.
- Skill names and display titles are still checked in code, because they are choices from a closed list rather than prose.
- Every KB experience needs at least one achievement.
- A long job history may exceed one page. This is reported, never fixed by dropping jobs.
- Ranking cost grows with KB size × number of requirements.

## Revisit when

- Reviews or evaluation find unsupported claims in generated text.
- Ranking every achievement becomes too slow or expensive.
- Older jobs regularly push the resume over the page limit.
