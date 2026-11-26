---
id: 5
title: Baseline runs
labels: wayfinder:task
parent: 1
blocked_by: [2]
assignee: claude
status: closed
---

## Question

Produce the baseline data: **3 full DEV runs on `gpt-6-luna` and 2 on `gpt-6.1-terra`**, recorded with the run recorder, current prompt and loop unchanged.

- Estimated spend about $7 (~$0.50 per luna run, ~$3 per terra run); stop if real cost is far above the estimate.
- Resolution records: run ids, scores per run, real cost per run, and anything odd (timeouts, crashes, rate limits).

## Resolution

Five full DEV runs, current sample prompt and loop, recorded under `runs/` (code at `84098d9` plus fixes listed below).

| Run | Model | run id | Score | Cost | Wall time |
|---|---|---|---|---|---|
| luna 1 | gpt-6-luna | run-22wyZLGdrPJErpmo53G5qh8dT | 26/43 (60.5%) | $0.104 | ~45 min (sequential) |
| luna 2 | gpt-6-luna | run-22x4ZuV8aEmboJFMV6ZhwMVBZ | 26.6/43 (61.9%) | $0.120 | 295 s (-j 8) |
| luna 3 | gpt-6-luna | run-22x4bpw7hidr5fsuYoepaXKdU | 25.6/43 (59.5%) | $0.104 | 258 s |
| terra 1 | gpt-6.1-terra | run-22x4dWC6gFETaAgQhrAhEptkV | 17/43 (39.5%) | $0.663 | 403 s |
| terra 2 | gpt-6.1-terra | run-22x4g8SbHctJ7biEorv8sHQyx | 18/43 (41.9%) | $0.598 | 323 s |

Facts for later tickets:

- **Luna is stable run to run (59.5–61.9%) but individual tasks are not:** many tasks flip between runs (e.g. t02, t08, t13, t21, t24, t29, t43), so per-task conclusions need several runs.
- **Terra scores far below luna (≈41% vs ≈61%) at ~5.5× the cost.** Unexpected; the failure analysis must explain it before the model ticket uses it.
- **Always failed on all 5 runs:** t03, t23, t26, t30, t40. Always passed: t04, t05, t09, t15, t20, t22, t42.
- **Trial endings:** luna 3–4 parse failures per run end the trial with no answer (19–21 unparseable replies per run, mostly the output cap); terra 0–1.
- Spend so far on the map: about $1.75 (baseline $1.59, smoke tests and one aborted run the rest).
- Operational fixes made while running (no agent behaviour change): `-j/--jobs` parallel trials, its unfiltered-run bug, a 90 s timeout on model requests. One luna run was aborted when the Mac slept (record kept as `__ABORTED-sleep`, excluded); runs now go under `caffeinate -i`.
