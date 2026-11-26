---
id: 12
title: How does every trial end with a deliberate answer?
labels: wayfinder:grilling
parent: 1
blocked_by: [9]
assignee: claude
status: closed
---

## Question

Failure classes 1 and 5 (Where are points lost?): luna loses 3.33 points/run to trials that end with no answer after the output cap is hit twice, terra 22.5 to made-up OUTCOME_ERR_INTERNAL with no error behind it. What does the harness guarantee: how capped/unparseable replies are handled (cap size, reasoning effort, retries, falling back to a final answer), when ERR_INTERNAL is allowed at all, and what happens near the step limit? Code-catchable; frame within What is our core strategy, and how does it differ from published agents?

## Resolution

Decided with the user (2026-11-26). On Pydantic AI style b these are a safety net: the prototype
already answered 129/129 trials with no made-up ERR_INTERNAL.

1. **Capped reply → retry with lower reasoning effort** (medium → low → none), not the same request.
2. **Never end silently:** if a step still can't be parsed, code makes one final "report now" call
   (final-answer output only, reasoning off, full history).
3. **OUTCOME_ERR_INTERNAL only when a tool error happened in the trial;** otherwise code rejects it
   with "no error happened; continue the task", at most twice per trial.
4. **Step limit:** warn the model with 5 steps left; at the limit, force the "report now" call.
5. **Keep the 4096 output cap** (later raised to 8192 in How does the harness keep side effects inside the task's scope?). A higher cap is allowed by the rules, but the sample's 16384 still
   failed (luna's runaways don't converge) and each runaway costs ~30 s at 4096. Luna's default
   reasoning effort (low vs medium) is a separate experiment under the evaluation protocol.
