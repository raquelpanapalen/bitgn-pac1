---
id: 1
title: Improve the PAC1 agent score
labels: wayfinder:map
status: closed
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
- **Overall goal (user, 2026-11-26): a harness and agent as efficient as possible while
  generalising as much as possible** — to unseen tasks in general, not only DEV and PROD.
- **Phases (user, 2026-11-26):** (1) PROD stays held out (totals only) until DEV is a
  consistent 100% with general rules; (2) then check PROD and use it as a guide to make the
  agent and harness generalise — fixes stay general rules, PROD shows where generality is
  missing.
- **Phase 2 goal (user, 2026-11-26): keep DEV at ~99% and raise PROD to 99%.** Every change is a
  general rule or code expected to hold on unseen workspaces; measured on DEV (2 runs, mean must stay
  about ≥42) and PROD (2 runs, must clearly rise) — from experiment 21 on (user, 2026-11-26: fewer runs,
  faster iterations; ±1 task is noise at 2 runs). A change that only helps one set is treated as suspect.
- **Runs per experiment (user, 2026-11-27): exactly 2 DEV + 2 PROD runs for every tested experiment**, including
  security-sensitive changes; no extra DEV runs.
- **Phase 2 started (user, 2026-11-26):** after milestone 2 (PROD fell while DEV rose), PROD per-task
  feedback is opened for analysis; improvements must target generalisation, not PROD tasks.
- **Optimise for PROD, not DEV.** A change is accepted only if it explains a failure
  class across tasks; no rules keyed to a specific DEV task or its task hint.
- **Differ from published solutions where possible.** Published agents are evidence
  of what works and a bar to beat, not a template. Each proposal in the spec says how
  it differs from the published approach; adopting a published technique as-is
  needs an explicit reason (e.g. table stakes to score at all).
- **Target: at least 80% on PROD at the lowest cost that reaches it.** Every
  proposal in the spec is judged by its contribution to that target and its cost.
- **Built on Pydantic AI, style b** (native tool calls, Responses API, pinned 2.74.0):
  every check below lives in its hooks, deps and output validators.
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
- [When is a change a real improvement?](0007-real-improvement-test.md): 3 full luna DEV runs per change, gain = mean +2 tasks; PROD as held-out test at milestones only, terra only at milestones.
- [Where are points lost?](0006-where-points-are-lost.md): 13 failure classes; ~10.6 of luna's 16.9 lost points/run are code-catchable, the top three (no answer, missing answer value, made-up ERR_INTERNAL) are worth up to ~7.7; terra's deficit is giving up with ERR_INTERNAL and not writing.
- [What is our core strategy, and how does it differ from published agents?](0009-our-differentiating-strategy.md): luna proposes, code decides; attack order answer guarantee → answer shape → search → scope → outcome; no coding-agent wrapper, scanners, classifiers or multi-phase pipelines.
- [Should the agent harness be built on Pydantic AI, and in which step style?](0011-pydantic-ai-prototype.md): yes, style b (native tools, Responses API), pinned 2.74.0; prototype scored 32.7/43 (≈76%) at $0.05/run vs baseline 26.1.
- [How does every trial end with a deliberate answer?](0012-answer-guarantee.md): retry capped replies with lower reasoning effort, forced "report now" call, ERR_INTERNAL only after a real tool error, step-limit warning; cap later raised to 8192.
- [How is the final answer's value, format and references produced?](0013-answer-shape.md): refs = model refs ∪ files read/changed/hit, as bare paths; typed `answer` vs `summary`; read every record the answer depends on.
- [How does the agent search and count without silently missing results?](0016-complete-search.md): in-memory vault copy (≤~500 files, else lazy) doubling as shadow vault; uncapped search with explicit truncation markers, `count`, path-substring `find`, runtime `date` tool.
- [How does the harness keep side effects inside the task's scope?](0015-side-effect-scope.md): stage changes in the copy, apply only after an accepted OK answer; deletes need a verified quoted instruction; diff review step; cap 8192.
- [How does the agent choose the outcome?](0014-outcome-decision.md): written outcome policy (denial only for untrusted content), not-found ⇒ clarification checked in code, sender facts in code, fresh-context outcome judge measured separately.
- [Where does gpt-6-luna fall short of terra, and can the harness close it?](0008-main-model.md): luna stays the only agent model; terra = milestone reference and fallback judge candidate.
- **Milestone 1** ([experiment log](assets/experiment-log.md)): luna 61% → 92% on DEV through experiments 1–3 (judge rejected); PROD 83.7% (target ≥80% met) at $0.18/run; terra on the new loop 95% DEV.

- **Phase 2 and the experiments closed (user, 2026-11-28):** final code `97b1278` (experiment 30 + X14b hardening).
  `gpt-6-luna` scores 42.9/43 on DEV (last 8 runs) and 101.8/104 (97.9%) on PROD (last 10 runs), at $0.05 per DEV run
  and $0.21 per PROD run. Targets met: ≥80% PROD (milestone 1, blind: 83.7%) at the lowest cost; phase 2 goal ~99%
  DEV, PROD close to 99%. Untested proposals (X18, X19, X21+X18) are in the experiment log.

## Not yet specified

- **Per-class fixes beyond the five design tickets.** Smaller classes (e.g. AGENTS.md
  precedence over explicit user instructions) may need their own questions once the
  strategy and the outcome policy are set.

## Out of scope

- Non-OpenAI models (user decision).
- Human-in-the-loop during a run (forbidden by the rules).
- Implementing the improvements: that starts after the spec, from its tickets.
- Coding-agent wrappers (Codex CLI, Claude Code), regex injection scanners, classifier
  front-ends, multi-phase plan/validate pipelines, DEV-task-specific rules: ruled out in
  What is our core strategy, and how does it differ from published agents?
