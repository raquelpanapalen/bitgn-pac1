---
id: 1
title: Improve the PAC1 agent score
labels: wayfinder:map
status: open
---

## Destination

A ranked **improvement spec** for a `gpt-6-luna` agent with a tight harness, aiming
for at least 80% on PROD at the lowest cost: each proposed change is tied to a
failure class measured in DEV traces, with expected gain and cost, aimed at
generalising to the hidden PROD set. Ready to slice into implementation tickets.

## Notes

- Domain: BitGN PAC1 benchmark. Vocabulary lives in [GLOSSARY.md](../GLOSSARY.md);
  challenge rules summarised in the [DEV task inventory](assets/dev-task-inventory.md).
- Skills: `grilling` + `domain-modeling` for grilling tickets, `research` for research tickets.
- **Optimise for PROD, not DEV.** A change is accepted only if it explains a failure
  class across tasks; no rules keyed to a specific DEV task or its task hint.
- **Differ from published solutions where possible.** Published agents are evidence
  of what works and a bar to beat, not a template. Each proposal in the spec says how
  it differs from the published approach; adopting a published technique as-is
  needs an explicit reason (e.g. table stakes to score at all).
- **Target: at least 80% on PROD at the lowest cost that reaches it.** Every
  proposal in the spec is judged by its contribution to that target and its cost.
- **Tight harness, cheap model.** The code does the work, the model only
  interprets: anything checkable (schemas, dates, counts, refs, sender matching,
  diff scope) is done in code, leaving the model the judgement calls.
- **Models:** OpenAI only. The agent model is `gpt-6-luna`; `gpt-6.1-terra` is the
  reference to measure the harness against, not a candidate.
- **Budget:** $30 of model spend for data gathering and analysis. Stop and ask only
  if a run costs far more than estimated or the budget would be exceeded.
- **Keep moving (user, 2026-11-25):** when a ticket closes, start the next frontier
  ticket directly without asking; this includes the runs inside a ticket. HITL
  tickets still need the user for their decisions.
- **Groundwork exception:** this map may execute two task tickets (run recording,
  baseline runs) because the analysis needs their data. Everything else is decisions.
- Tracker: local markdown, see [README](README.md). Frontier: `uv run python wayfinder/frontier.py`.

## Decisions so far

<!-- one line per closed ticket -->

- [What can the benchmark environment do that the sample ignores?](0003-unused-environment-capabilities.md): grading is on calls/outcome/refs/side effects; sample silently caps search at 20, can finish without an Answer, never reads GetTrial, and has no free single-task mode.
- Charting decision (user): target ≥80% on PROD at lowest cost, `gpt-6-luna` in a tight harness, `gpt-6.1-terra` only as reference. Grounded in How do the best public PAC1 agents work? (gpt-5.4-mini 82%, Qwen-27B 70/104 with tight harnesses).
- [How do the best public PAC1 agents work?](0004-best-public-pac1-agents.md): blind winners scored 87–92 on the PROD Hall of Fame with code-enforced verification and runtime-tracked refs; wrapping Codex CLI with hand-tuned DEV rules is the crowded path; DEV perfection doesn't transfer (43/43 → 70/104).
- [Record every run](0002-record-every-run.md): runs are recorded under `runs/`; luna t01 costs ~$0.005 (full run ~$0.25), luna's replies run away on ~12% of calls, and BitGN's server logs aren't exposed.
- [What can Pydantic AI do for our agent harness?](0010-pydantic-ai-capabilities.md): its hooks, deps, output validators and batched calls fit the tight harness; risks are release churn, Responses API needed for native tools on luna, and defaults that end trials.
- [Baseline runs](0005-baseline-runs.md): luna ≈61% (±1) at ~$0.11/run, terra ≈41% at ~$0.63/run; 5 tasks always fail, many tasks flip between runs.

## Not yet specified

- **Fixes per failure class.** Once the failure analysis ranks the classes, each big
  class becomes a design question (e.g. how the agent treats untrusted inbox content,
  how it chooses an outcome, how it limits side effects, how it cites references).
  Likely mix of prompt, control-loop and tool-handling changes.
- **Context and step budget.** Whether long trials degrade because the whole log is
  resent each step; depends on what traces show about trial length and token use.
- **Harness correctness gaps.** The environment research found likely point leaks
  outside the agent's reasoning: silent 20-result cap on search/find, trials ending
  without an Answer, refs not using canonical paths. Whether each costs real points
  is for the failure analysis to confirm; then they become fix proposals in the spec.
- **Generalisation check.** How we gain confidence a change helps PROD when PROD
  gives no feedback. PROD has 104 tasks to DEV's 43, and DEV-perfect agents have
  dropped to ~67% on PROD; candidate approaches are held-out DEV tasks, seeded trial
  variation, and perturbed copies of DEV tasks. Likely folds into When is a change a
  real improvement? once its baseline input exists.

## Out of scope

- Non-OpenAI models (user decision).
- Human-in-the-loop during a run (forbidden by the rules).
- Implementing the improvements: that starts after the spec, from its tickets.
