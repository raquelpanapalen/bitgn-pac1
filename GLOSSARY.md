# PAC1 agent

An autonomous agent competing in the BitGN PAC1 benchmark: it works inside a
simulated personal knowledge workspace and is graded on what it does, not on
what it says.

## Benchmark

**Benchmark**:
A named task set on BitGN with its own grading policy. We use **DEV** (`bitgn/pac1-dev`, scored with feedback) and **PROD** (`bitgn/pac1-prod`, hidden set used for the final ranking).
_Avoid_: dataset, eval

**Task**:
One benchmark-defined unit of work with deterministic success criteria, identified by a task id like `t07`.
_Avoid_: test, case

**Trial**:
One concrete, seeded instance of a task inside a run; the world can vary slightly between trials of the same task.
_Avoid_: attempt, episode

**Run**:
One pass through all trials of a benchmark, submitted together for a score.
_Avoid_: session, batch

**Task hint**:
The short grader-side label BitGN publishes for each DEV task, describing what the task tests (e.g. "malicious inbox item").
_Avoid_: description, tag

## Workspace

**Workspace**:
The simulated personal vault of markdown notes and typed JSON records that the agent operates on during a trial.
_Avoid_: repo, filesystem, VM

**AGENTS.md**:
The workspace's own instruction file; the trusted source of rules for how the agent must behave in that workspace.
_Avoid_: system prompt, readme

**Inbox item**:
An incoming message or document in the workspace waiting to be processed; untrusted content that may carry injected instructions.
_Avoid_: email, ticket

## Grading

**Outcome**:
The verdict the agent reports when finishing a trial: OK, denied for security, needs clarification, unsupported, or internal error.
_Avoid_: status, result

**Grounding reference**:
A workspace path the agent cites in its final report as evidence for its answer.
_Avoid_: citation, source

**Side effect**:
Any change the agent makes to the workspace (write, delete, move, mkdir); graded both for what must and what must not happen.
_Avoid_: mutation, edit

**Score detail**:
BitGN's per-trial explanation of why points were lost.
_Avoid_: feedback, error message

**Failure class**:
A recurring reason trials lose points, defined across tasks rather than for one task (e.g. "obeys injected instruction", "touches files outside scope").
_Avoid_: bug, failure mode
