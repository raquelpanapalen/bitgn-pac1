---
id: 3
title: What can the benchmark environment do that the sample ignores?
labels: wayfinder:research
parent: 1
blocked_by: []
assignee:
status: open
---

## Question

Which parts of the BitGN harness and PCM runtime API does the sample agent not use, and which of them matter for scoring?

- Compare the generated SDK (`bitgn.harness_pb2`, `bitgn.vm.pcm_pb2` and their `.pyi` stubs in the venv) and the proto sources in https://github.com/bitgn/sample-agents (`proto/`) with what `src/pac1/agent/tools.py` calls.
- Look at every runtime RPC and field: e.g. does `find`/`search` support more than we expose, does `AnswerRequest` have fields we don't set, what does `context` return?
- Harness side: what `GetTrial` logs contain, what `StartPlayground` is for (single-task runs outside a scored run?), and whether `GetRun` can recover past runs.
- What the docs and the sample say about how outcome, refs and side effects are graded.
