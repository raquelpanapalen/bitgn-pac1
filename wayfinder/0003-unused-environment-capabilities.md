---
id: 3
title: What can the benchmark environment do that the sample ignores?
labels: wayfinder:research
parent: 1
blocked_by: []
assignee: claude
status: closed
---

## Question

Which parts of the BitGN harness and PCM runtime API does the sample agent not use, and which of them matter for scoring?

- Compare the generated SDK (`bitgn.harness_pb2`, `bitgn.vm.pcm_pb2` and their `.pyi` stubs in the venv) and the proto sources in https://github.com/bitgn/sample-agents (`proto/`) with what `src/pac1/agent/tools.py` calls.
- Look at every runtime RPC and field: e.g. does `find`/`search` support more than we expose, does `AnswerRequest` have fields we don't set, what does `context` return?
- Harness side: what `GetTrial` logs contain, what `StartPlayground` is for (single-task runs outside a scored run?), and whether `GetRun` can recover past runs.
- What the docs and the sample say about how outcome, refs and side effects are graded.

## Resolution

Findings: branch `research/unused-environment-capabilities` (commit `1fe941a`),
file `research/unused-environment-capabilities.md`. Read with
`git show research/unused-environment-capabilities:research/unused-environment-capabilities.md`.

Answer, highest likely score impact first:

1. Search/find results are capped at 20 by our schema (runtime accepts any limit, 0 = unlimited) and truncation is never signalled; counting/listing tasks can silently go wrong.
2. Trials can end without any Answer (30-step cap, exception in the loop, failed Answer not retried); likely loses the outcome check.
3. Grading checks tool calls, outcome, refs and side effects ("and only those"); prose mostly not, except exact-answer tasks.
4. Refs format is undocumented, and the model never sees the canonical path returned by the runtime (matters for the case-sensitive tasks).
5. EndTrial no longer grades; only SubmitRun scores.
6. No unscored single-task mode: StartPlayground returns UNIMPLEMENTED. Every test is a real run.
7. Filtered runs start every trial and leave the skipped ones unended, so a filtered run's total score is meaningless (verified in harness.py).
8. GetTrial (score detail, paginated server logs incl. CHANGE events, call/error counts) and GetRun are unused; run/trial ids are never logged, so past runs can't be recovered.
9. All other runtime request fields are already reachable; search regex is probably RE2.
10. Call cap (~1000 per trial) is not a constraint. PROD hides task hints and seals results.

Still open, needs a recorded DEV run: exact refs format, whether reads are graded, find name-matching, GetTrial content before vs after SubmitRun. Folded into Where are points lost?.
