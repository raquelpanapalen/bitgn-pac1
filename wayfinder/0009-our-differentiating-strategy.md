---
id: 9
title: What is our core strategy, and how does it differ from published agents?
labels: wayfinder:grilling
parent: 1
blocked_by: [4, 6]
assignee: claude
status: closed
---

## Question

Given what published PAC1 agents do (How do the best public PAC1 agents work?)
and where our baseline loses points (Where are points lost?), what core strategy
does our agent take, and how is it deliberately different from the published ones?

- Separate table stakes (needed to score at all, fine to share with others) from
  the distinctive bet we make.
- Already decided: a tight harness around `gpt-6-luna` where code does the checkable work. This ticket decides its shape.
- The bet must target the biggest failure classes, not be novel for its own sake.
- Output: one-paragraph strategy plus the list of directions it rules out; these
  frame every fix ticket that graduates from the fog.

## Resolution

Decided with the user (2026-11-26).

**Core bet: luna proposes, code decides.** Everything the grader sees is assembled and
checked by code: (1) code guarantees a deliberate final answer; (2) the answer value,
format and refs are built by code from typed fields and tracked reads/changes;
(3) mutations are staged in a shadow vault and checked against the task's scope before
they reach the vault; (4) security and trust facts (sender match, lookalike domains, OTP
rules) are computed in code and given to the model as data; (5) the outcome is checked
against those facts. Published winners rely on a frontier model plus gates; we rely on
`gpt-6-luna` and make code own everything graded.

**Order of attack (by code-recoverable points):** answer guarantee (~4.7 luna points/run),
answer value/format/refs (~3.9), complete search, side-effect scope, then the outcome
decision (mostly judgement). First milestone (PROD check, terra reference) after the
first two.

**Ruled out:** wrapping a coding agent (Codex CLI, Claude Code); regex injection scanners;
classifier front-ends; multi-phase plan/validate pipelines; hand-tuned rules for specific
DEV tasks.

**Adopted as table stakes:** refs tracked by code, typed final outcome, preloaded context,
dates and counts computed in code.

**Deferred:** a separate outcome judge is decided in How does the agent choose the outcome?
