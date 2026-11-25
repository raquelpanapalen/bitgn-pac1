---
id: 6
title: Where are points lost?
labels: wayfinder:research
parent: 1
blocked_by: [5]
assignee:
status: open
---

## Question

From the baseline records, which failure classes account for the lost points?

- For every trial scoring below 1.0: read the score detail and the trace, and assign one or more failure classes (see GLOSSARY.md). Start from the groups in the [DEV task inventory](assets/dev-task-inventory.md) but let the traces drive the classes.
- For each class: points lost per run, tasks affected, whether it fails every time or only sometimes (across the 5 runs), and luna vs terra.
- Also measure steps, tokens and cost per trial, and where time goes.
- Output: a ranked table of failure classes with example trial evidence, linked from the resolution. No fixes yet; those become fog-graduated tickets.
