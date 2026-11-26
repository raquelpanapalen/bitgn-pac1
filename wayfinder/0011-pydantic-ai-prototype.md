---
id: 11
title: Should the agent harness be built on Pydantic AI, and in which step style?
labels: wayfinder:prototype
parent: 1
blocked_by: [5, 10]
assignee: claude
status: closed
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

## Resolution

Prototype: branch `prototype/pydantic-ai` (commit `afc5ccc`, never merged), code in
`src/pac1/agent/proto_pydantic_ai.py`, results in `prototype-results/README.md`.

**Verdict (user, 2026-11-26): build the agent harness on Pydantic AI, style b** — native
tool calls on the Responses API, framework-run loop, typed final answer, our checks in hooks
and output validators, our code sends the final `answer`. Pin `pydantic-ai-slim==2.74.0` and
upgrade deliberately. The user prefers it for readability.

Evidence (3 full luna DEV runs each, vs baseline 26.1/43):

- style a (NextStep via Pydantic AI, Chat API): 30.3 (+4.2 tasks), $0.10/run;
- **style b: 32.7 (+6.6 tasks, ≈76%), $0.05/run, ~12 s median trial, 129/129 trials answered, zero made-up ERR_INTERNAL**;
- b + two simple checks (no blind deletes, refs must be read/changed): 32.3, no measurable gain yet;
- prompt cache hit drops to ~70% on Responses (91% on Chat), still half the cost thanks to ~half the model calls.

The package (framework, API, history shape, batching, single grounding message) is credited as a
whole; style a's zero ERR_INTERNAL supports the hypothesis that the sample's `tool_calls`-to-undeclared-functions
history caused the made-up internal errors.
