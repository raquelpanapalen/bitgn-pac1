---
id: 10
title: What can Pydantic AI do for our agent harness?
labels: wayfinder:research
parent: 1
blocked_by: []
assignee: claude
status: closed
---

## Question

Which Pydantic AI capabilities could our agent harness use, and how would each map
onto the tight-harness strategy (code does the checkable work, `gpt-6-luna` only
interprets)?

Survey the full feature set from primary sources (official docs at ai.pydantic.dev,
the pydantic/pydantic-ai repo source, changelog), at the current release:

- Agent loop and control: `agent.run`/`iter`, graph nodes, stopping, step and
  usage limits, history processors, message history access.
- Tools: function tools, `RunContext` and deps, toolsets, tool preparation and
  dynamic availability, parallel tool calls, tool retries, deferred / approval-required
  tools, MCP.
- Output: output types and modes (tool, native, prompted), output functions,
  output validators and `ModelRetry`, typed final outcomes.
- Hooks and extension points: anything that runs before/after model requests or
  tool calls (wrappers, capabilities, event streams, instrumentation), and what
  each can see or veto.
- OpenAI specifics: Chat vs Responses models, structured outputs, reasoning effort,
  prompt caching behaviour, model settings (max tokens), error types on the output cap.
- Observability and testing: usage/cost accounting, OpenTelemetry/Logfire, `TestModel`,
  `FunctionModel`, evals (pydantic-evals).
- Multi-agent: delegation, a second agent as outcome judge, model fallback.
- Risks: API stability and churn, overhead per step, anything that blocks our needs.

For each capability: what it does, a source link, and how we could use it for PAC1
(e.g. ref tracking in deps, pre-write diff gate in a tool wrapper, outcome check in an
output validator). Mark uses as inference.

## Resolution

Findings: branch `research/pydantic-ai-capabilities` (commit `2ef977f`), file
`research/pydantic-ai-capabilities.md` (researched `pydantic-ai-slim` 2.74.0 from source and docs;
offline experiments with `FunctionModel`/`TestModel`, no model calls). Read with
`git show research/pydantic-ai-capabilities:research/pydantic-ai-capabilities.md`.

Answer:

- **Fits the tight harness well.** About 30 hook points (run, node, model request, tool validate, tool execute, output); `before_tool_execute` can rewrite, reject (`ModelRetry`) or defer a call before it reaches the vault, so a pre-write diff gate fits there. Typed `deps` let code track reads, refs and mutations; an output validator checks refs and the outcome against code-computed facts (unread refs bounced back offline).
- **Batched calls:** one response can carry several tool calls, executed in order with sequential mode. This removes the one-action-per-step failure terra hit.
- **Error handling:** runtime errors as `ToolFailed` go back to the model without burning retries; output-cap truncation and the HTTP 400 surface as typed errors that two small hooks turn into a retry.
- **Plan then commit:** approval-required tools with an inline resolver give a natural shadow-vault step.
- **Limits, usage, tests:** `UsageLimits` (requests, tokens, cost per trial), per-step usage with cached tokens, `FunctionModel` for deterministic harness tests, pydantic-evals evaluators.
- **Outcome judge:** a second agent from our code; the note also reports an OpenAI Decisions API usable via `openai-decisions:gpt-6-luna` (agent-reported, unverified; check in the prototype).
- **Risks:** heavy churn (42 minor releases 2026-09-09 to 2026-11-25, several changing what is sent to OpenAI), so pin and upgrade deliberately; native tool calls with reasoning on `gpt-6-luna` require the Responses API, not Chat Completions; defaults that end a trial (retries 1, request limit 50, truncated output not retried, tool retry exhaustion raises) must be set explicitly; framework-written prompt text changes between releases, so the recorder must save full message history.
- Per-step overhead is negligible (~2.4 ms with 200 messages). Style (a) produces the same Chat request shape as today.
