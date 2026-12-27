# ADR-004: LLM access and job-aware writing

**Status:** Accepted  
**Date:** 2026-12-23

## Context

The application uses `GPT-OSS-20B` through the user's LiteLLM proxy. The writing stages could work from achievements alone, or also see what the job asks for. Seeing the requirements lets the writer lead with what matters and draw parallels, but it can also stretch the facts.

## Decision

1. All LLM calls go through one adapter to the LiteLLM proxy's OpenAI-compatible API.
2. Bullet writing receives the job requirements matched to the achievements it writes about. The title, skills, summary and headline stages receive all requirements, including those with no evidence. Writers may draw explicit parallels between related experience and a requirement.
3. Prompts require every activity, tool, number and result to come from the achievement, and say when no result is recorded.
4. The user corrects unwanted wording in the saved content file and re-renders.

## Alternatives considered

- **Hide the requirements from the writer:** prevents copied claims, but gives less tailored text.
- **Pass only terms shared by the job and the record:** safe, but the writer cannot draw parallels between related technologies.

## Consequences

- Bullets are more relevant, for example presenting RabbitMQ work as event-driven experience transferable to Kafka.
- The model can overstate a parallel or invent a detail. In testing, one prompt produced a believable but false "reduced deployment time by 40%". A revised prompt produced no invented numbers in six bullets, which is too few to rule it out.
- Runtime checks cover citations only ([ADR-003](003-mvp-scope-and-grounding.md)), plus a warning for numbers missing from the source. Invented tools and activities are not flagged, so the user should still read the review report.
- The summary or headline could claim a requirement the user has no evidence for. The user accepts this risk and checks both in the review report.
- Job descriptions and achievements are sent to whichever host the proxy uses.

## Revisit when

Invented details appear regularly in reviews.
