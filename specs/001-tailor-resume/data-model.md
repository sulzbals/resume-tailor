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

## Priority

| Label | Priority |
|---|---|
| critical | 5 |
| high | 4 |
| medium | 3 |
| low | 1 |

A must-have is then raised to at least 4, and a nice-to-have is lowered to at most 2.

## Years of experience

The combined length of all jobs, counting overlapping months once and rounding down to whole years. Current jobs count up to the run date.

## Run states

```text
started → KB loaded → [fit report ready → content ready] → document assembled → rendered → compiled → succeeded
```

Any step can move the run to `failed` with at least one `RunError`; completed files are kept. Fit mode succeeds at "fit report ready". Render mode skips the bracketed steps. A page overflow fails the run after the PDF is written.
