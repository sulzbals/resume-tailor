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
- **Time varies.** One earlier fit report took 3 minutes with 11 achievements, against 1.5 to 2 minutes in later runs of the same job. Full runs are timed below.

One run of `ml-platform.txt` failed with HTTP 400 because the computer went to sleep during a request. It was repeated.

## Tailored resumes (SC-007, SC-008)

Run on 2026-12-27 with `GPT-OSS-20B` and the final Phase 5 prompts. Every bullet, summary and headline was compared with its cited achievements. A claim counts as unsupported if it adds a fact, or changes what a result means.

The comparison and corrections were made by Claude, not by the user, so the final judgment on SC-007 is the user's.

| Job | Unsupported before correction | After correction | Warnings | Model time |
|---|---|---|---|---|
| `python-backend.txt` | 2 | 0 | 0 | 157 s |
| `multi-agent-ai.txt` | 0 | 0 | 0 | 100 s |
| `ml-platform.txt` | 1 | 0 | 0 | 159 s |

The three claims, corrected in `content.yaml` and rendered again without the model:

| Text | Problem |
|---|---|
| Summary: "while mentoring junior engineers" | The record lists mentoring only; "junior engineers" comes from the job post |
| Bullet: "reducing deployment time from two days to 20 minutes" | The record gives the time to create an environment |
| Summary: "shortening new deployments from two days to 20 minutes" | The same |

No invented number or technology was found in these three resumes. All of them fit on one page.

### Repeated from a clean checkout

On 2026-12-28, every scenario in [quickstart.md](quickstart.md) was run from a fresh clone. For scenario 4, the proxy was not stopped; the key was removed and the configuration pointed at a closed port.

| Job | Must-haves found | Unsupported before correction | After correction | Model time |
|---|---|---|---|---|
| `python-backend.txt` | 6 of 6 | 2 | 0 | 115 s |
| `multi-agent-ai.txt` | 7 of 7 | 0 | 0 | not comparable |
| `ml-platform.txt` | 8 of 8 | 0 | 0 | not comparable |
| `ml-platform.txt`, 50 achievements | not counted | not counted | not corrected | 217 s |

The second and third jobs ran at the same time, which slowed both. The two unsupported claims were the same kinds as before: "mentoring juniors", and "deployment time" for the time to create an environment. Claude made the comparison and corrections again.

In this run, the fit report called "Mentor two junior engineers" missing although "Mentoring" is recorded. The skill was still listed on the resume, because code adds every recorded skill that a requirement names.

### 50 achievements

**SC-008: met.** The ML platform job, the slowest of the three, took 3 min 38 s with `examples/resume-tailor-50.yaml`. An earlier run with the previous prompts took 4 min 27 s, so the margin under 5 minutes can be as small as half a minute.

The wording of this run was read but not corrected. Its summary said that automating training pipelines reduced "build time from two hours to 25 minutes", which joins two unrelated achievements. The number warning flagged it, because the achievement with that number was not cited.

### Prompt versions

| Version | Change | Unsupported claims in the three resumes |
|---|---|---|
| 1 | Starting point | 7, including "reduced handovers by 30%" for an assistant that handles 30% of questions without a handover |
| 2 | Results must keep their meaning; overall bullets name no tools; code joins the headline from a title and areas | 4 |
| 3 (kept) | No closing phrases such as "enhancing..."; no details from the requirements | 3 |

After the last run, code was added to restore recorded capitals in headlines ("api design" becomes "API design"). It has a unit test and does not affect the counts.

### Known weaknesses

- **Summaries need the closest reading.** Two of the three claims, and the mixed-up result in the 50-achievement run, were in summaries. They can also exceed the requested 50 words.
- **"Mentoring junior engineers" appeared with every prompt version**, despite explicit rules against it.
- **Unrelated skills can fill the skills section** when few match, such as "Team coordination" for the multi-agent job.
- **Retries are not recorded.** No run failed because of an output token limit, so the limits are unchanged, but a reply that was cut off and then repeated would not show.
