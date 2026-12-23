# Resume Tailor — Design Documentation (Draft v0.3)

A LangGraph-based, evidence-grounded resume-tailoring engine. It takes a job description, analyzes requirements, ranks achievements from an **external** career knowledge base, produces JD-specific content, **assembles it with canonical static profile facts**, then deterministically renders LaTeX and compiles PDF.

## Documentation

| Document | Scope |
|---|---|
| [Product specification](docs/product-spec.md) | Goals, MVP and v1 scope, static/generated content, policies and success criteria |
| [Architecture](docs/architecture.md) | Two input paths, components and dependency boundaries |
| [Domain model](docs/domain-model.md) | Structured source data, run configuration, assembled `ResumeDocument`, error codes and invariants |
| [Workflow](docs/workflow.md) | Nine original logical stages plus static loading and assembly operations |
| [Stage contracts](docs/stage-contracts.md) | Inputs, outputs and invariants for every operation |
| [Evaluation plan](docs/evaluation-plan.md) | Retrieval, grounding, deterministic selection, assembly and PDF checks |
| [ADR-001](docs/decisions/001-evidence-first-architecture.md) | Why evidence matching precedes wording |
| [ADR-002](docs/decisions/002-static-data-and-assembly.md) | Why canonical facts are loaded and assembled deterministically |
| [ADR-003](docs/decisions/003-mvp-scope-and-grounding.md) | MVP scope, experience inclusion and the limits of grounding checks |
| [ADR-004](docs/decisions/004-llm-access-and-job-aware-writing.md) | LLM access and drawing parallels between the job and the experience |

## Responsibility boundaries

- **External career knowledge base (private):** canonical contact information, education, publications, experience metadata, permitted titles and factual achievement records.
- **Application:** data schemas, selection policies, retrieval/ranking, prompts, LangGraph graph, deterministic assembly, renderers and code tests.
- **External evaluation dataset:** real JDs, annotations and expected evidence matches; app unit tests can use synthetic fixtures.
- **Derived artifacts:** embedding indexes, generated `.tex`, `.pdf` and run diagnostics are not canonical career records.

## Content handling

| Class | Examples | Policy |
|---|---|---|
| Canonical fields | Name, contact, institutions, dates, publication metadata, employer | Copy from validated records; no LLM rewriting |
| Selected canonical records | Which degrees/publications appear | Deterministic policy or explicit IDs; no invented records |
| Constrained model choices | Display title, included skills | LLM picks from values in the KB; code validates the choice |
| Generated content | Summary, headline, skills grouping, experience bullets | LLM-written, citing achievement IDs |

An experience **entry** is mixed content: employer and dates are canonical; the display title is chosen from an allowed list; its bullets are generated from achievements. Every job in the knowledge base appears, with at least one bullet.

**Review before sending:** the engine checks that generated text cites real achievements, not that the wording matches them. It warns about numbers missing from the source, but not about other invented details. Each run produces a report showing generated text beside its sources.

## Local setup example

```yaml
knowledge_base:
  type: filesystem
  path: ../career-knowledge-base
rendering:
  template: classic
  max_pages: 1
llm:
  base_url: http://localhost:4000/v1
  model: GPT-OSS-20B
sections:
  contact: { enabled: true }
  education: { enabled: true, mode: explicit_ids, ids: [edu-ufpr-bsc] }
  publications: { enabled: false }
```

**Change in v0.3:** Resolves contradictions in v0.2 and defines the MVP. Achievement selection is now deterministic, every experience is always shown, all configuration uses one shape, and retrieval is a pass-through until an index is needed.

The specifications are provisional contracts, not finished implementation code.
