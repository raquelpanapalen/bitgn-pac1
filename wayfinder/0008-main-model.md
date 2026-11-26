---
id: 8
title: Where does gpt-6-luna fall short of terra, and can the harness close it?
labels: wayfinder:grilling
parent: 1
blocked_by: [5, 6]
assignee: claude
status: open
---

## Question

The agent model is `gpt-6-luna` (user decision); `gpt-6.1-terra` is the reference.
On the baseline, which failure classes does luna suffer from that terra doesn't,
and for each one: can the harness close the gap in code, or does it need model
judgement luna lacks? Input: terra's deficit is giving up with a made-up ERR_INTERNAL and almost never writing (Where are points lost?); test the hypothesis that replaying steps as `tool_calls` to undeclared functions causes it (the Pydantic AI prototype runs both history shapes). If any gap can't be closed, is a narrow escalation to a
stronger model for that step worth its cost against the ≥80% PROD target?
