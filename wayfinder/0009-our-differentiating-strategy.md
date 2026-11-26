---
id: 9
title: What is our core strategy, and how does it differ from published agents?
labels: wayfinder:grilling
parent: 1
blocked_by: [4, 6]
assignee: claude
status: open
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
