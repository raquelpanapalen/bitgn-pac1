---
id: 10
title: What can Pydantic AI do for our agent harness?
labels: wayfinder:research
parent: 1
blocked_by: []
assignee: claude
status: open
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
