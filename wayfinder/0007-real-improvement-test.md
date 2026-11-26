---
id: 7
title: When is a change a real improvement?
labels: wayfinder:grilling
parent: 1
blocked_by: [5]
assignee: claude
status: closed
---

## Question

Given the run-to-run noise measured in the baseline, what protocol decides that an agent change really improved the score?

- How many runs per variant, on which tasks (full set or affected subset), with which model, and what difference counts.
- How to keep it within budget, and how it protects against overfitting to DEV.

## Resolution

Decided with the user (2026-11-26), based on the Baseline runs spread (luna 25.6–26.6 of 43):

1. **3 full luna DEV runs per change**, compared with the 3 luna baseline runs (~$0.33, ~15 min per change).
2. **A change is a real gain when its 3-run mean beats the baseline mean by ≥2 tasks (~5 points).** Smaller positive gains: run 3 more and decide on 6 vs 6.
3. **Always the full 43-task DEV set**, never a targeted subset, so regressions elsewhere show up.
4. **PROD is the held-out test**, run only at milestones (a batch of accepted changes), never per change; its per-task feedback is never read while designing fixes. Every change must also be stated as a general rule writable without seeing any one DEV task. (BitGN's quickstart says PROD is currently open with feedback outside the competition window; confirm on the first milestone run that a score comes back.)
5. **Terra only at milestones** as the reference, alongside the PROD check.
