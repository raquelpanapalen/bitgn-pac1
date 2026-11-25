---
id: 2
title: Record every run
labels: wayfinder:task
parent: 1
blocked_by: []
assignee: claude
status: open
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
