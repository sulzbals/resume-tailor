# Architecture — v0.2

## Context

A local-first Python/LangGraph workflow that may be invoked from a CLI or external assistant. Canonical career records and real evaluation datasets are external. MCP remains an optional adapter, not a graph dependency. Static records and generated content use separate processing paths and converge in **deterministic resume assembly**.

```mermaid
flowchart TD
    Caller["CLI / external assistant"] --> API["Application API / optional MCP"]
    API --> Graph["LangGraph tailoring workflow"]
    JD["Job description"] --> Graph
    KB[("External career knowledge base")] --> Repo["Validated repository adapter"]
    Repo --> Retrieve["Hybrid retrieval + ranking"]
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

## Components and ownership

| Component | Responsibility | May invoke LLM? |
|---|---|---|
| Interface adapter | Validate request, choose template/policy, expose results | No |
| Workflow engine | Execute decomposition, fan-out retrieval/ranking, text generation | Delegates to providers |
| Knowledge repository | Load and validate canonical experiences, achievements, profile, education, publications | No |
| Retrieval + ranking | Match achievements to JD requirements and classify evidence strength | Optional |
| Generated-content writer | Selected evidence -> bullets, skills, summary, headline | Yes |
| **Static data loader** | Load exact canonical fields; resolve IDs and inclusion policies | **No** |
| **Resume assembler** | Merge canonical/selected/generated data into validated document; enforce ordering and invariants | **No** |
| LaTeX renderer | Escape and format structured document with versioned template | **No** |
| PDF compiler/validator | Compile and report PDF/page/layout diagnostics | **No** |

## Data flow and ownership

- **Dynamic path:** JD -> requirements -> evidence matches -> selected achievements -> generated sections.
- **Static path:** validated canonical repository -> configured selection policies -> selected immutable records.
- **Assembly boundary:** both paths feed one `ResumeDocument`. Assembly does not invent or paraphrase data; it may format dates, order entries, and apply template constraints.
- **Rendering boundary:** the renderer receives only the assembled document, with no direct access to the KB or JD.

`ExperienceSection` is intentionally mixed: company, location and dates are canonical; chosen job title is a validated allowed title; bullets are generated with evidence references. This avoids incorrectly modeling entire experience entries as LLM output.

## Dependency rules

- Domain schemas do not depend on MCP, LangGraph or LaTeX.
- Repository adapter is read-only during tailoring.
- Static loader and assembler cannot call an LLM.
- Generated skills cannot promote an unsupported JD technology to a verified personal skill.
- Renderers never select career facts; selections are resolved before rendering.
- Derived embeddings, `.tex`, PDFs and diagnostics are not the knowledge base.
- Template/version/config are explicit run inputs; reproducibility requires pinning them.

## Execution model

1. Validate inputs and load a run-level snapshot/version of the career KB.
2. Stage 1 decomposes the JD.
3. Stages 2 and 3 fan out over requirements, then aggregate evidence scores.
4. Stages 4–7 select and produce generated content based on the matched facts.
5. The **Static Data Loader** loads contact, education, publication and employment metadata and applies deterministic selections. It may run in parallel with dynamic stages after the KB snapshot is fixed.
6. The **Resume Assembler** merges both paths and validates the final object.
7. Stage 8 renders LaTeX; stage 9 compiles and checks constraints.

## Error behavior

- Missing, incompatible, ambiguous or conflicting canonical records: stop with descriptive schema/selection error.
- No evidence for a JD requirement: record the gap; do not invent evidence.
- Unsupported section/template combination: explicit configuration error.
- LLM structured-output failure: bounded retry, then error.
- PDF compilation failure or overflow: return diagnostic; no automatic rewriting in v1.

## Future extensions

Durable HITL checkpoints, MCP tools, editable review controls, additional renderers, alternate embeddings and model backends. None changes the canonical/static vs generated distinction.
