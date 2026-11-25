---
id: 11
title: Should the agent harness be built on Pydantic AI, and in which step style?
labels: wayfinder:prototype
parent: 1
blocked_by: [5, 10]
assignee:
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
- Judge readability with the user: the user values clean code.
