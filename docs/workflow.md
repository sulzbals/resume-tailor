# Workflow Specification — v0.2

## Logical flow

Preserve the original nine JD-tailoring stages, but add **two deterministic operations** before rendering: static-data loading and resume assembly. The loader may execute earlier/in parallel; assembly must wait for generated sections and selected canonical records.

```mermaid
flowchart TD
    JD["Job Description"] --> S1["1. JD Decomposition"]
    S1 --> S2["2. Achievement Retrieval (fan-out)"]
    S2 --> S3["3. Achievement Ranking"]
    S3 --> S4["4. Experience Selection + Writing"]
    S4 --> S5["5. Skills Writing"]
    S5 --> S6["6. Summary Writing"]
    S6 --> S7["7. Headline Writing"]
    KB[("External Career KB")] --> S2
    KB --> Loader["Static Data Loader (deterministic)"]
    Config["Selection Policy + Template"] --> Loader
    Loader --> Assembly["Resume Assembly (deterministic)"]
    S7 --> Assembly
    Config --> Assembly
    Assembly --> S8["8. LaTeX Generation"]
    S8 --> S9["9. PDF Compilation + Validation"]
```

## Stage boundaries

- Stages **1–3** establish requirements, match quality and candidate evidence.
- Stage **4** performs globally constrained achievement selection and writes experience bullets; the selected display title must be approved in canonical experience metadata.
- Stages **5–7** generate grouped skills, summary and headline from the verified evidence portfolio.
- **Static Data Loader** loads/copies contact, education, publications and canonical experience fields; applies explicit inclusion policies. It does not use the JD to invent, rewrite or infer static facts.
- **Resume Assembly** joins generated sections with selected canonical facts, sets section order and validates a complete `ResumeDocument`. This is a deterministic operation.
- Stage **8** renders the already assembled document as `.tex`; stage **9** compiles to PDF and checks constraints.

## Graph state (illustrative)

```python
class TailoringState(TypedDict, total=False):
    job_description: str
    kb_snapshot_id: str
    constraints: dict
    selection_policy: dict
    requirements: list[dict]
    candidate_matches: list[dict]
    ranked_matches: list[dict]
    fit_analysis: dict
    selected_achievement_ids: list[str]
    generated_content: dict
    selected_canonical_data: dict
    resume_document: dict
    tex_path: str
    pdf_path: str
    compile_report: dict
    errors: list[dict]
```

Actual implementation should use typed, versioned Pydantic models rather than unvalidated dictionaries.

## Concurrency

- Retrieval fans out one worker per JD requirement (e.g. LangGraph `Send`) and uses reducers to aggregate results.
- Static-data loading can run concurrently once a run-level immutable KB snapshot is selected.
- The assembler runs only after both `generated_content` and `selected_canonical_data` are available. It must not observe different KB versions across branches.

## Selection behavior

- `education: explicit_ids` renders the specified degrees in specified order, without paraphrasing.
- `publications: disabled` excludes the section, even though canonical publications remain in the KB.
- `experiences` are chosen via evidence selection and constraints; canonical employer/date fields remain unchanged.
- Optional static records may be omitted to respect space constraints. This is a **record selection**, not rewriting of factual content.

## Page budgets and failure

Template-dependent line/section budgets may inform achievement selection, but the PDF compiler determines actual page count. If the assembled content overflows, return layout diagnostics; no silent fact dropping or automatic rewrite in v1.

## V1 assumptions

No HITL, no automatic revision loop, immutable KB snapshot per run, structured LLM stage outputs, deterministic assembly and rendering.
