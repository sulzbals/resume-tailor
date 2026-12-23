# Contract: LLM Calls

One adapter sends every request to the LiteLLM proxy (`POST /v1/chat/completions`). Reasons for these rules are in [research.md](../research.md).

## Every call

- Temperature 0, a strict JSON schema, an output token limit and a timeout.
- System and user messages are separate. Untrusted text appears only in the user message, inside delimiters.
- A reply is invalid if it is truncated, fails the schema, or uses an ID or value that was not supplied.
- At most three attempts, then `LLM_OUTPUT_INVALID`. Connection, authentication and timeout failures end as `LLM_REQUEST_FAILED`. Authentication failures are not retried.
- Contact details are never sent.

## Calls by stage

| Stage | Calls | Receives | Job text? | Returns |
|---|---|---|---|---|
| 1. Decomposition | 1 | Job description | Yes | Requirements with category and importance label |
| 3. Ranking | 1 per requirement | Requirement, all achievements | Yes | Relevant matches only; empty list allowed |
| 4b. Title | 1 per job with several allowed titles | Requirements, allowed titles | Yes | One title from the list |
| 4b. Bullet | 1 per bullet plan | Cited achievements, matched requirements | Yes | Bullet text |
| 5. Skills | 1 | Requirements, eligible skill names | Yes | Groups of names from the list |
| 6. Summary | 1 | Requirements, selected achievements, titles, calculated years of experience | Yes | Text and achievement IDs |
| 7. Headline | 1 | Requirements, selected achievements, titles | Yes | Text and achievement IDs |

- Only decomposition receives the raw job description. Later stages receive the extracted requirements, still marked as untrusted.
- Overall bullets receive no requirements, since none matched.
- Writing prompts allow explicit parallels, require every activity, tool, number and result to come from the achievements, and state when a result is not recorded.
- Skill group names are limited to 40 characters.
- Code, not the LLM, assigns requirement IDs, priorities, bullet citations and the achievement IDs for each skill.
- If ranking is truncated or times out, the achievements are split in half and ranked in two calls. Each half has its own three attempts, and a single achievement is never split.
