---
id: 16
title: How does the agent search and count without silently missing results?
labels: wayfinder:grilling
parent: 1
blocked_by: [9]
assignee: claude
status: closed
---

## Question

Failure classes 4 and 9: search/find capped at 20 results with no truncation signal (t30 counts lines in a 1025-line file), premature conclusions from partial scans, `find` needing exact glob basenames, dates taken from the model's head instead of the runtime (class 13 for terra). Which retrieval and computation moves to code (uncapped or paged search with a truncation flag, counting, date arithmetic), and what the tools expose to the model.

## Resolution

Decided with the user (2026-11-26). Fact: recorded vaults have 5–135 files at depth 2, one with
368 (t31); BitGN allows ~1000 calls per trial and does not grade reads.

1. **In-memory vault copy at trial start** (full tree, then every file) when the vault has up to
   ~500 files; above that, copy folders lazily as the agent first touches them. Search, counting
   and dates run in code on the copy, without result caps. The copy is also the shadow vault.
2. **No silent truncation:** results shown to the model are cut only with an explicit marker
   (e.g. `[1025 matches, showing first 50 — use count or narrow the pattern]`), plus a `count`
   tool computing exact match/line counts in code.
3. **Friendlier find on the copy:** case-insensitive substring or glob over the full path.
4. **Date tool:** runtime "today" from BitGN's context, ± N days, weekday; instructions forbid the
   model's own idea of today.
5. **Copy stays current:** our write/delete/move/mkdir tools update the copy whenever they change
   the real vault; no re-reads.
