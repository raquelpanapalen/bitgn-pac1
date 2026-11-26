---
id: 12
title: How does every trial end with a deliberate answer?
labels: wayfinder:grilling
parent: 1
blocked_by: [9]
assignee: claude
status: open
---

## Question

Failure classes 1 and 5 (Where are points lost?): luna loses 3.33 points/run to trials that end with no answer after the output cap is hit twice, terra 22.5 to made-up OUTCOME_ERR_INTERNAL with no error behind it. What does the harness guarantee: how capped/unparseable replies are handled (cap size, reasoning effort, retries, falling back to a final answer), when ERR_INTERNAL is allowed at all, and what happens near the step limit? Code-catchable; frame within What is our core strategy, and how does it differ from published agents?
