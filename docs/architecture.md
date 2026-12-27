# Architecture — v0.3

## Context

A local-first Python/LangGraph workflow that may be invoked from a CLI or external assistant. Canonical career records and real evaluation datasets are external. MCP remains an optional adapter, not a graph dependency. Static records and generated content use separate processing paths and converge in **deterministic resume assembly**.

```mermaid
flowchart TD
    Caller["CLI / external assistant"] --> API["Application API / optional MCP"]
    API --> Graph["LangGraph tailoring workflow"]
    JD["Job description"] --> Graph
    KB[("External career knowledge base")] --> Repo["Validated repository adapter"]
    Repo --> Retrieve["Retrieval (MVP: all achievements) + ranking"]
    Retrieve --> Graph
    Graph --> LLM["LLM adapter"]
    Graph --> Dynamic["Generated sections: bullets, skills, summary, headline"]
    Repo --> Static["Deterministic static data loader + selection policy"]
    Static --> Assembly["Deterministic resume assembly + schema validation"]
    Dynamic --> Assembly
    Assembly --> Document["ResumeDocument"]
    Document --> Latex["Deterministic LaTeX renderer"]
    Latex --> PDF["Compiler + layout checks"]
    Evals[("External evaluation corpus")] --> Runner["Evaluation runner"]
    Runner --> Graph
    Runner --> Assembly
```

The MVP exposes only the CLI. MCP and the evaluation runner are later additions.

## Components and ownership

| Component | Responsibility | May invoke LLM? |
|---|---|---|
| Interface adapter | Validate request, choose template/policy, expose results | No |
| Workflow engine | Execute decomposition, fan-out ranking, selection and text generation | Delegates to providers |
| Knowledge repository | Load and validate canonical experiences, achievements, profile, education, publications | No |
| Retrieval + ranking | Match achievements to JD requirements and classify evidence strength | Ranking only |
| Achievement selector | Choose achievements for bullets under a budget, covering every experience | **No** |
| Generated-content writer | Selected evidence -> bullets, titles, skills, summary, headline | Yes |
| **Static data loader** | Load exact canonical fields; resolve IDs and inclusion policies | **No** |
| **Resume assembler** | Merge canonical/selected/generated data into validated document; enforce ordering and invariants | **No** |
| LaTeX renderer | Escape and format structured document with versioned template | **No** |
| PDF compiler/validator | Compile and report PDF/page/layout diagnostics | **No** |

## Data flow and ownership

- **Dynamic path:** JD -> requirements -> evidence matches -> selected achievements -> generated sections.
- **Static path:** validated canonical repository -> configured selection policies -> selected immutable records.
- **Assembly boundary:** both paths feed one `ResumeDocument`. Assembly does not invent or paraphrase data; it may format dates, order entries, and apply template constraints.
- **Rendering boundary:** the renderer receives only the assembled document, with no direct access to the KB or JD.

`ExperienceSection` is intentionally mixed: company, location and dates are canonical; the job title is chosen by the LLM from the allowed list and validated; bullets are generated with evidence references. This avoids incorrectly modeling entire experience entries as LLM output.

## Dependency rules

- Domain schemas do not depend on MCP, LangGraph or LaTeX.
- Repository adapter is read-only during tailoring.
- Static loader, achievement selector and assembler cannot call an LLM.
- Contact details are never sent to the LLM. JD text and achievement records are, so the provider choice is a privacy decision. All calls go through one adapter to the user's LiteLLM proxy.
- Bullet writing receives the matched job requirements; the title, skills, summary and headline stages receive all of them. Writers may draw parallels to them ([ADR-004](decisions/004-llm-access-and-job-aware-writing.md)).
- Generated skills cannot promote an unsupported JD technology to a verified personal skill.
- Renderers never select career facts; selections are resolved before rendering.
- Derived embeddings, `.tex`, PDFs and diagnostics are not the knowledge base.
- Template/version/config are explicit run inputs; reproducibility requires pinning them.

## Execution model

1. Validate inputs and load an immutable KB snapshot, identified by a content hash plus the git commit if available.
2. Stage 1 decomposes the JD.
3. Stage 2 supplies candidates (all achievements in the MVP); stage 3 fans out over requirements, then aggregates evidence scores.
4. Stage 4 selects achievements in code and writes bullets; stages 5–7 write skills, summary and headline.
5. The **Static Data Loader** loads contact, education, publication and employment metadata and applies deterministic selections. It may run in parallel with dynamic stages after the KB snapshot is fixed.
6. The **Resume Assembler** merges both paths and validates the final object.
7. Stage 8 renders LaTeX; stage 9 compiles and checks constraints.

## Error behavior

- Missing, incompatible, ambiguous or conflicting canonical records: stop with descriptive schema/selection error.
- No evidence for a JD requirement: record the gap; do not invent evidence.
- Unsupported section/template combination: explicit configuration error.
- LLM structured-output failure: bounded retry, then error.
- PDF compilation failure: return diagnostics and logs.
- Page overflow: return the PDF with a layout error and mark the run failed; no automatic rewriting in v1.

Error codes are defined in the [domain model](domain-model.md) and assigned to stages in the [stage contracts](stage-contracts.md).

## Future extensions

Hybrid retrieval with an embedding index, durable HITL checkpoints, MCP tools, editable review controls, automated claim checking, additional renderers and model backends. None changes the canonical/static vs generated distinction.
