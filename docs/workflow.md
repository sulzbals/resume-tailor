# Workflow Specification — v0.3

## Logical flow

The nine original JD-tailoring stages are preserved, with stage 4 split into deterministic selection (4a) and LLM writing (4b). Deterministic KB loading, static-data loading and resume assembly surround them.

```mermaid
flowchart TD
    KB[("External Career KB")] --> Load["KB loading + validation"]
    Load --> Snap["Immutable KB snapshot"]
    JD["Job Description"] --> S1["1. JD Decomposition"]
    S1 --> S2["2. Achievement Retrieval (MVP: all achievements)"]
    Snap --> S2
    S2 --> S3["3. Achievement Ranking (fan-out)"]
    S3 --> S4a["4a. Achievement Selection (deterministic)"]
    S4a --> S4b["4b. Experience Writing (fan-out)"]
    S4b --> S5["5. Skills Writing"]
    S5 --> S6["6. Summary Writing"]
    S6 --> S7["7. Headline Writing"]
    Snap --> Loader["Static Data Loader (deterministic)"]
    Config["Run config + Template"] --> Loader
    Loader --> Assembly["Resume Assembly (deterministic)"]
    S7 --> Assembly
    Config --> Assembly
    Assembly --> S8["8. LaTeX Generation"]
    S8 --> S9["9. PDF Compilation + Validation"]
```

## Stage boundaries

- Stages **1–3** establish requirements, match quality and the fit report.
- Stage **4a** selects achievements in code under a global bullet budget. Stage **4b** writes the bullets and picks an approved display title.
- Stages **5–7** generate skills, summary and headline from the evidence.
- The **Static Data Loader** copies contact, education, publications and canonical experience fields and applies the section policies. It never uses the JD.
- **Resume Assembly** joins both paths and validates a complete `ResumeDocument`.
- Stage **8** renders `.tex`; stage **9** compiles the PDF and checks constraints.

## Graph state

The graph in `src/resume_tailor/workflow.py` keeps only what one stage passes to another. Types are defined in the [domain model](domain-model.md).

```python
class State(TypedDict, total=False):
    requirements: list[JobRequirement]
    matches: Annotated[list[EvidenceMatch], operator.add]
    fit_report: FitReport
    # Only set when tailoring
    plans: list[BulletPlan]
    written: Annotated[list[GeneratedExperienceContent], operator.add]
    skill_groups: list[SkillGroup]
    summary: GroundedText
    headline: GroundedText
```

The job description, KB snapshot and configuration do not change during a run, so they are passed to the stages directly. The last node, `build`, runs the Static Data Loader, assembly, rendering and compilation. Render mode calls the same code without the graph. Results, warnings and errors are collected in `RunResult`.

## Concurrency

- Ranking fans out one worker per JD requirement with LangGraph `Send`, plus one that compares education with all requirements, and a reducer aggregates the matches. Retrieval will fan out the same way once it is more than a pass-through.
- Experience writing fans out one worker per job. Skills, summary and headline then run one after another.
- `llm.max_concurrency` limits how many workers run at once. The default is 1: the tested proxy accepts parallel requests, but each one then takes longer ([measurements](../specs/001-tailor-resume/research.md#r7-speed)).
- The Static Data Loader runs just before assembly, on the same snapshot. A mistake in a section policy that is only found there therefore stops a tailoring run after the text is written. `content.yaml` is already saved, so the user can correct the policy and use render mode.

## Selection behavior

- **Experiences:** every KB experience appears with at least one bullet. Evidence decides which achievements are used, never which jobs are shown. A job without usable evidence gets one concise bullet on its overall achievements.
- **Education and publications:** the configured policy decides. A disabled section is excluded even though its records remain in the KB.
- Records are never omitted to save space. The user can shorten the resume by changing the policy or the bullet budget.

## Correcting the output

Each tailoring run saves its generated content. The user can edit it and re-render without the LLM; see [Run modes](stage-contracts.md#run-modes).

## Page budgets and failure

The bullet budget limits length, but only compilation determines the page count. If the content overflows, the PDF is returned with a layout error and the run is marked failed. A long job history may therefore need two pages.

## V1 assumptions

No HITL, no automatic revision loop, immutable KB snapshot per run, structured LLM outputs, deterministic selection, assembly and rendering.
