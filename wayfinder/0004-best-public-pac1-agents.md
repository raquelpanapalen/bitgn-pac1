---
id: 4
title: How do the best public PAC1 agents work?
labels: wayfinder:research
parent: 1
blocked_by: []
assignee: claude
status: closed
---

## Question

What do the top PAC1 (and earlier BitGN/ERC3) agents do differently from the sample, judging by primary sources?

- Leaderboards: https://bitgn.com/l/pac1-dev and https://bitgn.com/l/pac1-prod (top scores, models used, OSS entries).
- Public repos and write-ups by participants and the organiser (BitGN GitHub org, the BitGN newsletter at bitgn.substack.com, linked post-mortems).
- Capture architecture patterns (planning, verification passes, security screening of inbox content, outcome selection, reference handling), the score each reached, and the model it used. Note which ideas are OpenAI-compatible.

## Resolution

Findings: branch `research/best-public-pac1-agents` (commit `8d76089`), file
`research/best-public-pac1-agents.md`. Read with
`git show research/best-public-pac1-agents:research/best-public-pac1-agents.md`.

Answer:

1. Only the blind Hall of Fame boards are signal. Live boards are saturated (15 accounts at 104/104 on PROD, top 20 all 43/43 on DEV, a DEV leader named `code-without-llm`). Overfitting is measured: 43/43 DEV → 70/104 PROD. PROD has 104 tasks vs 43 on DEV.
2. Blind winners: Operation Pangolin (92 Ultimate / 87 Accuracy, Claude Opus; single execute_code tool, scratchpad, ~11 named gates, verify() that blocks submission in code) and Codex-on-Rails (87 Accuracy, gpt-5.4 via Codex CLI; MCP vault server with server-side ref tracking and syntax checks on every write).
3. Top OpenAI entries: Codex-on-Rails 87; Codex CLI + 100-line AGENTS.md with offline one-change-at-a-time rule evolution 84/83; gpt-5.4 + skill classifier + runtime-tracked refs 83.
4. Strongest evidence: refs taken from runtime bookkeeping, not chosen by the model.
5. Also strong: forced typed final outcome, explicit written policy for choosing the outcome, preloaded context, frontier model, dates and counts computed in code.
6. Where winners still lost points: malformed YAML in outbox emails, wrong finance numbers at the last step, CLARIFICATION given where DENIED_SECURITY was expected; hidden harmful instructions, batch deletes, indirectly described entities, dates.
7. Crowded path: wrap Codex CLI / Claude Code with a policy file and hand-tune trap rules on DEV. Classifier front-ends, multi-phase pipelines, regex injection scanners and DSPy prompt optimisation have weak or negative blind evidence.
8. Unexplored (inference): shadow-vault diff check in code before writes are replayed; validating records against the vault's own schemas; separate outcome judge from a fresh context; voting across read-only passes; security facts computed in code and handed to the model as data; code-mode on plain OpenAI function calling; testing on perturbed DEV tasks.
