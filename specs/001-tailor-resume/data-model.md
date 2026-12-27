# Data Model: Tailor a Resume to a Job Description

The [domain model](../../docs/domain-model.md) is the source of truth for fields, types, validation rules, selection rules and assembly invariants. This page maps the spec to it and adds what the plan introduces.

## Spec entities

| Spec entity | Type |
|---|---|
| Career profile | `CareerProfile`, `ContactInfo`, `Education`, `Publication` |
| Job | `Experience` |
| Achievement | `Achievement` |
| Job requirement | `JobRequirement` |
| Evidence match | `EvidenceMatch` |
| Fit report | `FitReport`, `RequirementCoverage` |
| Resume content | `GeneratedContent` and its parts |
| Resume document | `ResumeDocument` |
| Review report | Markdown rendered from `ResumeDocument` and `CareerProfile`; no separate type |

## Added by this plan

| Type | Purpose |
|---|---|
| `LlmConfig` | Proxy address, model, concurrency and timeout; part of `RunConfig` |
| `Importance` | The label the LLM gives a requirement: critical, high, medium or low |

LLM reply shapes are private to the LLM stages and are not domain types. For example, a reply has an importance label where `JobRequirement` has a priority.

## Constrained fields

Tasks cite these names. The constraints themselves are defined once, in the [domain model contracts](../../docs/domain-model.md#illustrative-pydantic-contracts).

| Group | Fields |
|---|---|
| Records | `Education.start_date`, `Education.end_date`, `Experience.start_date`, `Experience.end_date`, `Experience.allowed_titles` |
| Configuration | `RecordSelection.mode`, `RecordSelection.max_items`, `KnowledgeBaseConfig.type`, `RenderingConfig.max_pages`, `BulletBudget.max_total`, `BulletBudget.max_per_experience`, `LlmConfig.max_concurrency`, `LlmConfig.timeout_seconds`, `RunConfig.language`, `RunConfig.section_order` |
| Evidence | `JobRequirement.category`, `JobRequirement.priority`, `EvidenceMatch.evidence_type`, `EvidenceMatch.relevance_score`, `RequirementCoverage.verdict` |
| Content | `BulletPlan.kind`, `ResumeBullet.kind`, `GroundedText.achievement_ids`, `Skill.achievement_ids`, `SkillGroup.skills`, `GeneratedExperienceContent.bullets` |
| Document | `ResumeExperience.start_date`, `ResumeExperience.end_date`, `ResumeExperience.bullets`, `ResumeDocument.language`, `ResumeDocument.section_order` |
| Run | `RunError.code`, `RunResult.status` |

## Priority

| Label | Priority |
|---|---|
| critical | 5 |
| high | 4 |
| medium | 3 |
| low | 1 |

A must-have is then raised to at least 4, and a nice-to-have is lowered to at most 2.

## Years of experience

The combined length of all jobs, counting overlapping months once and rounding down to whole years. Only completed months count: a current job counts up to the month before the run date.

## Run states

```text
started → KB loaded → [fit report ready → content ready] → document assembled → rendered → compiled → succeeded
```

Any step can move the run to `failed` with at least one `RunError`; completed files are kept. Fit mode succeeds at "fit report ready". Render mode skips the bracketed steps. A page overflow fails the run after the PDF is written.
