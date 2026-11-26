---
id: 13
title: How is the final answer's value, format and references produced?
labels: wayfinder:grilling
parent: 1
blocked_by: [9]
assignee: claude
status: closed
---

## Question

Failure classes 2, 11, 12 and the settled grading facts: the answer value must be in the message (3.00 luna points/run lost when it isn't), exact text scores 1.0 vs 0.6 for prose, list formats must match the request, refs must be bare workspace paths without `:line`. Which parts are typed fields filled by the model, which are derived or normalised by code (e.g. refs from tracked reads/changes), and how is the requested answer format enforced?

## Resolution

Decided with the user (2026-11-26). Context: Pydantic AI style b already puts bare values in the
message and drops `:line` refs; what remained were 4 "missing required reference" cases (3 runs),
all files the agent never read (e.g. t40 found accounts via search, never opened the manager record).

1. **Refs come from code:** the model's refs ∪ every file read, changed, or returned as a
   search/find hit, normalised to bare workspace paths. Extra refs are not penalised on DEV;
   check at the first PROD milestone that PROD doesn't penalise irrelevant refs.
2. **Typed answer has two fields:** `answer` (exactly the requested value in the requested format,
   empty when no value is asked) and `summary` (one line on what was done). Code sends `answer` as
   the message when filled, else `summary`.
3. **General instruction: read the record of every person or account the answer depends on**
   before answering; checked against tracked reads where possible; measured under the protocol.

Output tokens: capped by us at 4096 per reply (incl. reasoning); BitGN does not cap tokens.
