---
id: 6
title: Where are points lost?
labels: wayfinder:research
parent: 1
blocked_by: [5]
assignee: claude
status: open
---

## Question

From the baseline records, which failure classes account for the lost points?

- For every trial scoring below 1.0: read the score detail and the trace, and assign one or more failure classes (see GLOSSARY.md). Start from the groups in the [DEV task inventory](assets/dev-task-inventory.md) but let the traces drive the classes.
- For each class: points lost per run, tasks affected, whether it fails every time or only sometimes (across the 5 runs), and luna vs terra.
- For each class, say whether code could catch or prevent it (schema, date/count, refs, sender match, diff scope) or whether it needs model judgement.
- Also measure steps, tokens and cost per trial, and where time goes.
- Also settle the open facts from What can the benchmark environment do that the sample ignores?: exact refs format, whether reads are graded, how find matches names, and GetTrial content before vs after SubmitRun.
- Output: a ranked table of failure classes with example trial evidence, linked from the resolution. No fixes yet; those become fog-graduated tickets.
