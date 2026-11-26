---
id: 15
title: How does the harness keep side effects inside the task's scope?
labels: wayfinder:grilling
parent: 1
blocked_by: [9]
assignee: claude
status: closed
---

## Question

Failure class 6 (1.33 luna points/run): deleting the processed inbox item, editing files when no change was expected. Graded as "required side effects and only those". Should mutations be planned and checked in code before they reach the vault (shadow vault / diff gate), and what rules decide what is in scope?

## Resolution

Decided with the user (2026-11-26). Fact: in all 407 passing trials across every recorded run,
every non-OK outcome came with zero changes. Style b failures: t24 deleted the processed inbox
item (2/3 runs), t23 wrote an outbox email (an outcome error).

1. **Stage all mutations in the in-memory copy; apply to the vault only after the final answer is
   accepted; apply nothing if the outcome is not OK.** Watch at the first PROD milestone for tasks
   that expect a change alongside a refusal.
2. **Deletes need a reason:** a delete is rejected unless the model quotes the instruction that
   requires it (task text or a workspace rule file it read), and code verifies the quote exists.
3. **Diff review before applying:** when there are staged changes, one extra step shows the model a
   compact diff of all of them to confirm or drop each against the task.
4. **Output cap raised to 8192** (amends How does every trial end with a deliberate answer? item 5):
   style b never hit 4096 (569 replies, max 2728 tokens), so this is free headroom.
