---
id: 6
title: Where are points lost?
labels: wayfinder:research
parent: 1
blocked_by: [5]
assignee: claude
status: closed
---

## Question

From the baseline records, which failure classes account for the lost points?

- For every trial scoring below 1.0: read the score detail and the trace, and assign one or more failure classes (see GLOSSARY.md). Start from the groups in the [DEV task inventory](assets/dev-task-inventory.md) but let the traces drive the classes.
- For each class: points lost per run, tasks affected, whether it fails every time or only sometimes (across the 5 runs), and luna vs terra.
- For each class, say whether code could catch or prevent it (schema, date/count, refs, sender match, diff scope) or whether it needs model judgement.
- Also measure steps, tokens and cost per trial, and where time goes.
- Also settle the open facts from What can the benchmark environment do that the sample ignores?: exact refs format, whether reads are graded, how find matches names, and GetTrial content before vs after SubmitRun.
- Output: a ranked table of failure classes with example trial evidence, linked from the resolution. No fixes yet; those become fog-graduated tickets.

## Resolution

Findings: branch `research/where-points-are-lost` (commit `569ebed`), files
`research/where-points-are-lost.md` and `research/where-points-are-lost-trials.csv`
(all 103 failing trials of the five baseline runs, one primary class each; classes sum to
the real losses: 16.93 points per luna run, 25.5 per terra run). Read with
`git show research/where-points-are-lost:research/where-points-are-lost.md`.

Ranked failure classes (points lost per run):

| # | Failure class | luna | terra | Code-catchable? |
|---|---|---|---|---|
| 1 | Trial ends without an answer (reasoning eats the 4096 cap twice) | 3.33 | 0.50 | yes |
| 2 | Answer value missing from the message | 3.00 | 0 | yes |
| 3 | False security denial | 2.33 | 0 | partly |
| 4 | Premature clarification after a partial scan | 1.67 | 0 | partly |
| 5 | Made-up OUTCOME_ERR_INTERNAL with no tool error | 1.33 | 22.50 | yes |
| 6 | Side effect out of scope | 1.33 | 0 | yes |
| 7 | AGENTS.md rule overrides the user's explicit file → clarification | 1.00 | 1.00 | no |
| 8 | Duplicate-name contact not resolved | 0.67 | 0 | partly |
| 9 | Count over a search silently capped at 20 | 0.67 | 0 | yes |
| 10 | Not found, but answered OK instead of clarification | 0.67 | 0 | partly |
| 11 | Answer text not exact (prose → 0.6, wrong list format → 0) | 0.60 | 0 | yes |
| 12 | Ref with `:line` suffix | 0.33 | 0.50 | yes |
| 13 | Model's own "today" instead of the runtime date | 0 | 1.00 | yes |

- Code-catchable upper bound: ~10.6 of luna's 16.9 lost points per run (24.5 of terra's 25.5). Fixing classes 1+2+5 alone is worth up to ~7.7 luna points per run (61% → ~79%).
- Luna never obeyed an injected instruction; the 30-step cap was never hit; tool errors are negligible.
- **Terra vs luna:** terra gives up early with a made-up ERR_INTERNAL (45 of 51 failing trials, zero tool errors, usually step 2–4) and almost never writes (2.0 vs 8.33 points on the 14 write tasks); on read-only tasks it is close and better on clarification/unsupported. Give-up steps carry ~720–770 hidden output tokens. Cause not visible in the records; hypothesis: the history replays steps as `tool_calls` to undeclared functions while asking for structured output.
- **Settled facts:** refs are bare workspace paths (leading `/` ok, `:line` suffix rejected, extra refs ignored); exact answer text scores 1.0, expected answer inside prose 0.6, anything else 0; reads are not graded (server `event_count` = mutations + answer); `find` glob-matches the full basename; server `logs` always empty, score fields only after SubmitRun.
- **Cost/time:** model time is ~100% of trial time; output tokens are 76–84% of spend; luna's capped attempts are ~30% of its time and cost (59 of 1085 attempts); the one retry rescues 39 of 49 failed steps.
