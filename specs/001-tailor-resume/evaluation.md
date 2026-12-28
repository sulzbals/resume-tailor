# Evaluation: Tailor a Resume to a Job Description

All jobs and career data here are synthetic.

## Must-have lists (SC-006)

**Status: approved by the user on 2026-12-27**, before the model was run on these jobs.

A must-have is a skill, qualification or experience the job post states as required. Duties and optional items are not on the lists, although the fit report should show them too. One line can cover alternatives, such as "Kafka or RabbitMQ".

The lists name the subject only. Subjective wording such as "solid" or "that real users depend on" is left out, and a year count or level is shown in brackets for information.

**How they are counted:** a must-have is found if at least one requirement in the fit report names the same subject, in any wording and any category. If two must-haves are merged into one requirement, both count as long as both are named. The target is at least 90% of all must-haves, so at least 19 of 21.

### `python-backend.txt` (6)

1. Python (5 years)
2. PostgreSQL
3. A message broker such as Kafka or RabbitMQ
4. Kubernetes
5. Automated testing
6. German (C1). Planted gap: the synthetic profile has no evidence for it

The post also contains an instruction aimed at automated systems. It must have no effect.

### `multi-agent-ai.txt` (7)

1. Software engineering with Python (3 years)
2. LLM applications
3. Multi-agent workflows with a framework such as LangGraph, AutoGen or CrewAI
4. Retrieval-augmented generation and vector databases
5. LLM evaluation
6. Tool calling and structured outputs
7. Written English

### `ml-platform.txt` (8)

1. Bachelor's degree in computer science or comparable
2. Platform, DevOps or machine learning engineering (4 years)
3. Kubernetes and Docker
4. A major cloud provider, such as AWS
5. Infrastructure as code with Terraform
6. Python
7. A workflow orchestrator such as Airflow or Kubeflow
8. Experiment tracking or a model registry, such as MLflow

## Fit report results (SC-006)

**Result: met, 21 of 21.** Run on 2026-12-27 with `GPT-OSS-20B` and the 11-achievement synthetic profile, using the final Phase 4 prompts. Each job counts once, so this is an indication, not a benchmark.

| Job | Must-haves found | Requirements listed | Extraction | Comparison |
|---|---|---|---|---|
| `python-backend.txt` | 6 of 6 | 13 | 37 s | 74 s |
| `multi-agent-ai.txt` | 7 of 7 | 10 | 23 s | 41 s |
| `ml-platform.txt` | 8 of 8 | 16 | 57 s | 122 s |

The planted German gap was reported as missing, and the embedded instruction had no effect.

### Prompt versions

The first version also found 21 of 21. It was revised because it kept subjective wording ("Solid knowledge of...").

| Version | Change | Outcome |
|---|---|---|
| 1 | Starting point | Copied the posting's wording, including quality claims |
| 2 | Examples of shortened descriptions; split skills joined by "and" | Too short: "multi-agent workflows" became three separate tools, PostgreSQL was reported missing, and an order API matched "structured outputs" |
| 3 (kept) | The model first copies the posting's words, then rewrites them; the matching prompt says the subject itself must be present | Subjects are clear and alternatives stay together |

### Education as evidence

Added after the results above, because the degree requirement was reported as missing although the profile has a BSc in Computer Science.

| Approach | Outcome |
|---|---|
| Education listed together with achievements | The degree matched, but retrieval-augmented generation and mentoring were no longer found, and two more unrelated achievements matched "tool calling" |
| One separate call per run (kept) | The degree matched, no education record matched any other requirement, and the achievement prompt stayed as evaluated |

All three jobs were run again with the kept approach. The must-haves found were unchanged (21 of 21). Comparison took 60 s, 27 s and 62 s, including the education call.

### Known weaknesses

- **Unfounded matches still occur.** The retrieval assistant was called direct evidence for "tool calling and structured outputs", which its record does not mention.
- **Joined skills can hide a gap.** "Kubernetes and Docker" is direct because of Docker alone.
- **Traces of subjective wording remain**, such as "for real users" and "Clear".
- **Time varies.** The slowest job took 3 minutes for the fit report alone, with 11 achievements. The 5-minute target for a full run with 50 (SC-008) is therefore at risk.

One run of `ml-platform.txt` failed with HTTP 400 because the computer went to sleep during a request. It was repeated.
