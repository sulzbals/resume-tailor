# Resume Tailor — Design Documentation (Draft v0.2)

A LangGraph-based, evidence-grounded resume-tailoring engine. It takes a job description, analyzes requirements, retrieves and ranks achievements from an **external** career knowledge base, produces JD-specific content, **assembles it with canonical static profile facts**, then deterministically renders LaTeX and compiles PDF.

## Documentation

| Document | Scope |
|---|---|
| [Product specification](docs/product-spec.md) | Goals, v1 scope, static/generated content, policies and success criteria |
| [Architecture](docs/architecture.md) | Two input paths, components and dependency boundaries |
| [Domain model](docs/domain-model.md) | Structured source data, selections, assembled `ResumeDocument` and invariants |
| [Workflow](docs/workflow.md) | Nine original logical stages plus static loading and assembly operations |
| [Stage contracts](docs/stage-contracts.md) | Inputs, outputs and invariants for every operation |
| [Evaluation plan](docs/evaluation-plan.md) | Retrieval, grounding, deterministic selection, assembly and PDF checks |
| [ADR-001](docs/decisions/001-evidence-first-architecture.md) | Why evidence matching precedes wording |
| [ADR-002](docs/decisions/002-static-data-and-assembly.md) | Why canonical facts are loaded and assembled deterministically |

## Responsibility boundaries

- **External career knowledge base (private):** canonical contact information, education, publications, experience metadata, permitted titles and factual achievement records.
- **Application:** data schemas, selection policies, retrieval/ranking, prompts, LangGraph graph, deterministic assembly, renderers and code tests.
- **External evaluation dataset:** real JDs, annotations and expected evidence matches; app unit tests can use synthetic fixtures.
- **Derived artifacts:** embedding indexes, generated `.tex`, `.pdf` and run diagnostics are not canonical career records.

## Content handling

| Class | Examples | Policy |
|---|---|---|
| Canonical fields | Name, contact, institutions, dates, publication metadata, employer | Copy from validated records; no LLM rewriting |
| Selected canonical records | Which degrees/publications/experiences appear, selected title from allowed titles | Deterministic policy or explicit IDs; no invented records |
| Generated content | Summary, headline, skills grouping, evidence-grounded bullets | LLM-assisted as appropriate, with provenance |

An experience **entry** is mixed content: employer and dates are canonical; an allowed display title is selected; its bullets are generated from achievements.

## Local setup example

```yaml
knowledge_base:
  type: filesystem
  path: ../career-knowledge-base
retrieval:
  index_path: .cache/index
rendering:
  template: one-page-classic
  max_pages: 1
  sections:
    contact: { enabled: true }
    education: { enabled: true, selection: explicit_ids, ids: [edu-ufpr-bsc] }
    publications: { enabled: false }
```

**Change in v0.2:** After headline writing, a deterministic *Static Data Loader* loads canonical records and applies inclusion policies; a deterministic *Resume Assembler* combines static and generated sections into a validated `ResumeDocument`. The original stages 8–9 remain rendering and compilation.

The specifications are provisional contracts, not finished implementation code.
