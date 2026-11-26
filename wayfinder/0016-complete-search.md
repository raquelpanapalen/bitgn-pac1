---
id: 16
title: How does the agent search and count without silently missing results?
labels: wayfinder:grilling
parent: 1
blocked_by: [9]
assignee: claude
status: open
---

## Question

Failure classes 4 and 9: search/find capped at 20 results with no truncation signal (t30 counts lines in a 1025-line file), premature conclusions from partial scans, `find` needing exact glob basenames, dates taken from the model's head instead of the runtime (class 13 for terra). Which retrieval and computation moves to code (uncapped or paged search with a truncation flag, counting, date arithmetic), and what the tools expose to the model.
