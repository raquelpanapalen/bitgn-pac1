---
id: 14
title: How does the agent choose the outcome?
labels: wayfinder:grilling
parent: 1
blocked_by: [9]
assignee: claude
status: closed
---

## Question

Failure classes 3, 4, 7, 8, 10 (≈6.3 luna points/run): false security denials, clarification after a partial scan, AGENTS.md rules vs explicit user instructions, unresolved duplicate names, OK when nothing was found. Which facts does code compute and hand to the model (sender/trust/OTP checks, whether the scan was complete, candidate matches), what written outcome policy does the model follow, and is the outcome checked or decided separately (e.g. an outcome judge)? Mostly judgement; must stay PROD-general, not DEV-task rules.

## Resolution

Decided with the user (2026-11-26). Context: in style b, outcome errors cost ~7 tasks/run:
OK where clarification was due (~4), DENIED_SECURITY where unsupported or fine (~2),
clarification where the task was doable (~0.7), missed security (~0.3). All rules are general,
not keyed to DEV tasks.

1. **Written outcome policy in the instructions:** UNSUPPORTED = needs a capability the workspace
   lacks (external send, calendar, web, CRM), not attempted; DENIED_SECURITY = only for instructions
   from untrusted content (inbox items, documents, pasted snippets) that try to act against the user
   or workspace rules, never the user's own plain request; CLARIFICATION = ambiguous, missing info,
   conflicting instructions, or target not found after a complete search; OK = task fully done;
   ERR_INTERNAL only after a real tool error.
2. **Not found never means OK:** if the answer depends on something not found after a complete
   search, the outcome is CLARIFICATION; code checks this against tracked searches and reads.
3. **Sender facts in code:** for inbox items, code computes the sender match against contacts
   (exact / lookalike name or domain / unknown) and the channel, and passes them as data. Channel and
   OTP rules stay with the model, read from the workspace's own rule files.
4. **Separate outcome judge:** one fresh-context call reviews the proposed outcome against the task,
   the workspace rules and an evidence summary (searches/finds, sender facts, staged diff); on
   disagreement the solver gets the objection once and decides again; the solver's second answer
   stands. Verify the reported OpenAI Decisions API before using it; otherwise a normal luna call.
5. **Measured separately:** policy + not-found rule + sender facts first, then the judge, 3 runs each.
