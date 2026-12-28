# Contract: LLM Calls

One adapter sends every request to the LiteLLM proxy (`POST /v1/chat/completions`). Reasons for these rules are in [research.md](../research.md).

## Every call

- Temperature 0, a strict JSON schema, the output token limit for its stage and a timeout.
- System and user messages are separate. Untrusted text appears only in the user message, inside delimiters.
- A reply is invalid if it is truncated, fails the schema, or uses an ID or value that was not supplied.
- At most three attempts per call. After an invalid reply, the next attempt includes the validation error so the model can correct it. After a connection failure or timeout, the same request is sent again. Ranking handles truncation and timeouts differently (see below).
- When attempts run out, an invalid or truncated reply ends as `LLM_OUTPUT_INVALID`; a connection failure or timeout ends as `LLM_REQUEST_FAILED`. Failures that a repeat cannot fix, such as a rejected key or an unknown model, are not retried and also end as `LLM_REQUEST_FAILED`.
- Error messages never include the proxy's own error text, because it can repeat the key or the prompt.
- LangSmith tracing is switched off, even if its environment variables are set.
- Contact details are never sent.

## Calls by stage

| Stage | Calls | Receives | Job text? | Returns |
|---|---|---|---|---|
| 1. Decomposition | 1 | Job description | Yes | Requirements with category and importance label |
| 3. Ranking | 1 per requirement | Requirement without its expected depth, all achievements | Yes | Relevant matches only; empty list allowed |
| 3. Education | 1, or none without education records | All requirements, and the degree, field and dates of each education record | Yes | Relevant pairs only; empty list allowed |
| 4b. Title | 1 per job with several allowed titles | Requirements, allowed titles | Yes | One title from the list |
| 4b. Bullet | 1 per bullet plan | Cited achievements, matched requirements with their evidence type | Yes | Bullet text |
| 5. Skills | 1 | Requirements, eligible skill names | Yes | Groups of names from the list |
| 6. Summary | 1 | Requirements, selected achievements, titles, calculated years of experience | Yes | Text and achievement IDs |
| 7. Headline | 1 | Requirements, selected achievements, titles | Yes | One title from the list, 1 to 3 areas and achievement IDs; code joins them into the text |

- Only decomposition receives the raw job description. Later stages receive the extracted requirements, still marked as untrusted.
- Output token limits are fixed in code: decomposition 2,000; ranking 1,500 per call, including the education call; bullet 600; skills 1,000; summary 600; title 300; headline 300. These are starting values, to adjust if replies are cut off.
- "Requirements" in the table means all of them, including those with no evidence. Their expected depth is left out from ranking onwards. "Matched requirements" means only those with direct or transferable evidence.
- Overall bullets receive no requirements, since none matched.
- "Selected achievements" means those with a targeted bullet or, if there are none, all achievements the bullets cite.
- Writing prompts allow explicit parallels, require every activity, tool, number and result to come from the achievements, and state when a result is not recorded.
- Skill group names are limited to 40 characters.
- Code, not the LLM, assigns requirement IDs, priorities, bullet citations and the achievement IDs for each skill.
- If a ranking call is truncated or times out, it is not repeated. Its achievements are split in half at once and ranked in two calls, each with its own three attempts for other failures. Splitting happens at most twice (halves, then quarters). If a quarter, or a call with a single achievement, is still truncated or times out, the run stops with the matching error code and names the stage. No achievement is ever skipped.
