---
id: 11
title: Should the agent harness be built on Pydantic AI, and in which step style?
labels: wayfinder:prototype
parent: 1
blocked_by: [5, 10]
assignee: claude
status: open
---

## Question

Should the agent harness move to Pydantic AI, and if so with the current one-NextStep-per-step
structured output or with native tool calls (several actions per turn allowed)?

- Prototype: port the loop for `t01` (and one inbox/security task) in both styles, using the
  capabilities found in What can Pydantic AI do for our agent harness?, keeping the run
  recorder working.
- Run each on `gpt-6-luna` a few times; compare score, steps, cost, prompt-cache hit rate and
  code size against the Baseline runs.
- Constraints from What can Pydantic AI do for our agent harness?: pin the version; style (b)
  needs the Responses API for `gpt-6-luna` with reasoning, so compare its cache hit rate and cost
  against the Chat baseline; set retries, request limits and truncation handling explicitly;
  record the full message history. Try the pre-write gate in `before_tool_execute`, refs in deps,
  and the outcome check in an output validator. Verify the reported OpenAI Decisions API before
  relying on it.
- Judge readability with the user: the user values clean code.
