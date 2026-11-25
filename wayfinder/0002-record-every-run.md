---
id: 2
title: Record every run
labels: wayfinder:task
parent: 1
blocked_by: []
assignee: claude
status: closed
---

## Question

What must a run leave on disk so the failure analysis can be done without re-running? Do the groundwork (AFK):

- Save every trial under `runs/<run-id>/`: the full step log (model messages, tool calls, tool results, errors), token usage and cost per step, wall time, and BitGN's score and score detail. Save a `summary.json` per run with model, benchmark, git commit, prompt hash and per-task scores.
- After each trial, also save BitGN's server-side view from `GetTrial` (its logs, api_calls, api_errors).
- Harness fix agreed while charting: cap the model's per-reply output and retry once when a reply can't be parsed. The `gpt-6-luna` smoke test died after hitting 16,384 output tokens in one reply.
- Log run id and trial ids, and record trials that end without an Answer (and why).
- Filtered smoke runs: don't start trials that are filtered out, so their score isn't polluted (found by What can the benchmark environment do that the sample ignores?).
- Done when a `t01` run on each candidate model produces a complete record.

Resolution records: the record format, where it lives, and the per-task cost seen on `t01`.

## Resolution

Done in commit `9cf8753`. Every `pac1 run` now writes `runs/<UTC timestamp>__<run_id>/` (gitignored):

- `summary.json`: run id, benchmark, model, git commit + dirty flag, prompt hash, score, totals, and per task: steps, LLM calls, parse failures, prompt/cached/output/reasoning tokens, cost, tool errors, outcome, how the trial ended (`answered`, `answer_failed`, `step_limit`, `parse_failure`, `exception`), score and score detail.
- `trials/<task>.jsonl`: system prompt, grounding outputs, and per step every model attempt (tokens, cost, time, finish reason, error), the parsed NextStep, the tool call, its output or error.
- `trials/<task>.server.json`: BitGN's GetTrial view after EndTrial and after SubmitRun.

Harness fixes: replies capped at 4096 output tokens with one retry on an unparseable reply (incl. the HTTP 400 OpenAI returns at the cap); filtered runs only start the selected trials (task ids come from GetRun).

Facts for later tickets:

- **Cost of t01:** luna about $0.004–0.006 (14–16 steps, ~90% of prompt tokens cached); terra $0.012 for a 3-step trial. Rough full-run estimate: luna ~$0.25, terra ~$2–3.
- **Luna runs away on ~12% of calls:** 7 of ~100 calls hit the 4096 cap (normal replies are 100–300 tokens). The retry recovered all but one case, which ended the trial with "no answer provided" before the 400 was handled.
- **Results across 6 recorded t01 trials:** luna 4/5 passed (the fail was that crash); terra 0/1. Terra wanted to delete several files in one step, the one-action-per-step schema couldn't express it, and it gave up with OUTCOME_ERR_INTERNAL ("expected outcome OUTCOME_OK, got OUTCOME_ERR_INTERNAL").
- **BitGN server logs are not exposed:** GetTrial returns `event_count` and `api_calls` but an empty `logs` list, both before and after SubmitRun. Score detail comes only from SubmitRun / GetTrial.
- GetRun lists task ids for every trial before any starts.
