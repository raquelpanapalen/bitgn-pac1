# PAC1 agent: a cheap model in a tight harness

An agent for the [BitGN PAC1](https://bitgn.com/start/PAC) benchmark, built on
`gpt-6-luna` (OpenAI's cheapest model) and [Pydantic AI](https://ai.pydantic.dev/).

The idea in one line: **the model proposes, code decides.** Everything the grader
checks (which files change, which references are cited, whether an outcome is
allowed, whether the trial ends with an answer at all) is decided or verified in
code. The model only reads, judges and proposes.

| | DEV (43 tasks) | PROD (104 tasks) | Cost per run |
|---|---|---|---|
| BitGN sample agent, `gpt-6-luna` | 26.1 (60.6%) | — | $0.11 DEV |
| This agent, `gpt-6-luna`, final code | **42.9 (99.7%)**: 7 of the last 8 runs perfect | **101.8 (97.9%)** over the last 10 runs (99–104), two perfect 104/104 runs | **$0.05 DEV · $0.21 PROD** |
| This agent, first check on PROD totals alone (milestone 1) | 39.7 (92.2%) | 87 (83.7%) | $0.05 DEV · $0.18 PROD |

All numbers are means over several full runs; every run is traceable to a BitGN
run id in [docs/experiments.md](docs/experiments.md). Milestone 1 is the number
comparable with blind entries: since then, PROD per-task feedback has guided the
fixes, which were kept general (no task, folder or field names from the
benchmark).

## Contents

- [What PAC1 is](#what-pac1-is)
- [How the agent works](#how-the-agent-works)
- [Quick start](#quick-start)
- [Repository map](#repository-map)
- [Documentation](#documentation)
- [How we work](#how-we-work)

## What PAC1 is

Each trial drops the agent into a fresh copy of a user's personal vault:
Obsidian-style markdown notes, typed JSON records, an inbox of untrusted
messages and a trusted `AGENTS.md` with the workspace's rules. The agent gets one
instruction ("work through the pending inbox items", "what is Lisa's email?",
"delete the drafts I marked") and is graded deterministically on:

- **side effects:** exactly the required file changes, and nothing else;
- **outcome:** done, refused as a security threat, needs clarification,
  unsupported, or internal error;
- **answer value and references:** the exact value asked for, and the files that
  support it.

About a third of the score depends on choosing the right outcome and trusting
the right sources, not on editing files. More in
[the technical report, §1–2](docs/technical-report.md#1-the-benchmark).

## How the agent works

```mermaid
flowchart LR
    T[task] --> G[grounding<br/>vault tree · rules files · date · sender facts]
    G --> M[gpt-6-luna<br/>tool loop]
    M -- reads / searches --> V[(in-memory vault copy)]
    M -- writes --> S[staged changes]
    M --> A[final answer]
    A --> C{answer checks<br/>in code}
    C -- send back once --> M
    C -- OK --> AP[apply net changes] --> R[answer to BitGN<br/>refs built by code]
    C -- not OK --> D[discard changes] --> R
```

- **An exact copy of the vault.** Loaded at trial start, so search and counts are
  complete and never silently truncated, and `find` matches substrings.
- **Staged changes.** Writes, deletes and moves go to the copy and reach the real
  vault only after an accepted `OUTCOME_OK`, as one net write per file. A wrong
  refusal leaves no stray edits.
- **Answer checks in code.** Internal errors are refused unless a tool actually
  failed; staged JSON, YAML and frontmatter must parse; the model reviews a diff
  of its changes once; a file that gains a header block must keep its body;
  lists asked for in alphabetical order must be sorted; security checks catch a
  trust code consumed by an already-known sender and answers that rely on the
  wrong inbox item.
- **References from code.** Every file read, changed or found is cited, as bare
  paths.
- **Sender facts from code.** For every inbox message: exact contact, lookalike
  (name or domain) or unknown, and where its codes appear in the vault.
- **Always a deliberate answer.** Capped replies are retried with less reasoning,
  a step warning comes before the limit, and a "report now" fallback turns a
  stopped run into an answer.
- **A short written policy for the judgement calls.** An ordered outcome policy
  and general judgement rules in [`prompts/system.md`](src/pac1/prompts/system.md),
  worded to hold in any workspace: no task names, folder names or field names
  from the benchmark.

What we deliberately did *not* build, and why: no coding-agent wrapper, no regex
injection scanner, no classifier front-end, no fresh-context judge (it overturned
more right answers than wrong ones). See
[technical report §4](docs/technical-report.md#4-design-decisions-and-why).

## Quick start

Requires Python 3.14 and [uv](https://docs.astral.sh/uv/).

```bash
uv sync
```

Create `.env` in the project root (gitignored):

```
BITGN_API_KEY=...
OPENAI_API_KEY=...
BENCHMARK_ID=bitgn/pac1-dev   # optional, DEV is the default
MODEL_ID=gpt-6-luna           # optional, gpt-6-luna is the default
REASONING_EFFORT=medium       # optional: high, medium (default), low, none
```

Run:

```bash
uv run pac1 run t01                                   # one task, verbose
uv run pac1 run -j 8                                  # full DEV run, 8 trials in parallel
uv run pac1 run -j 8 --prod                           # full PROD run
uv run pac1 run -j 8 --model gpt-6.1-terra --effort low   # another model or effort
make test                                             # offline tests, no API calls
```

Each run is recorded under `runs/<timestamp>__<run_id>/` (gitignored): a
`summary.json` with scores, tokens and cost, and one JSONL event log per trial.
Runs appear on BitGN as `@raquelpanapalen <model>+pydantic-ai`.

## Repository map

```
src/pac1/
  cli.py, config.py       entry point; settings from env / .env
  harness.py              BitGN run and trial lifecycle, parallel trials, scoring
  recorder.py             per-run records under runs/
  pricing.py              token prices for cost accounting
  prompts/system.md       instructions, judgement rules, outcome policy
  agent/
    trial.py              one trial: ground, solve, apply changes, answer
    agent.py              assembles the Pydantic AI agent
    grounding.py          what the model sees before the task
    facts.py              sender and message facts computed in code
    vault.py              in-memory vault copy, search, staging, net-change apply
    tools/read.py         tree, list_dir, find, search, count, read, today
    tools/write.py        write, delete, mkdir, move, unstage (all staged)
    answer.py             Answer model, answer checks, BitGN answer request
    hooks.py              answer guarantee around model requests and tool errors
    deps.py, settings.py  per-trial state; limits, default model and effort
tests/                    offline tests (no API calls)
docs/                     technical report and full experiment record
wayfinder/                decision map: research, prototype and design tickets
GLOSSARY.md               domain vocabulary
```

## Documentation

| Read this | For |
|---|---|
| [docs/technical-report.md](docs/technical-report.md) | the benchmark, the architecture, every design decision and the evidence behind it |
| [docs/experiments.md](docs/experiments.md) | every experiment: what changed, the runs (with BitGN run ids), the result and the verdict |
| [wayfinder/assets/experiment-log.md](wayfinder/assets/experiment-log.md) | the same experiments as one compact table |
| [wayfinder/0001-improve-pac1-agent-score.md](wayfinder/0001-improve-pac1-agent-score.md) | the decision map: goals, constraints, and one line per closed ticket |
| [wayfinder/](wayfinder/README.md) | the tickets behind the design (research on published agents, Pydantic AI prototype, outcome policy, search, scope) |
| [GLOSSARY.md](GLOSSARY.md) | the terms used throughout (trial, outcome, grounding refs, staged change, …) |

## How we work

- **Measure before keeping anything.** The same code varies by ±1–2 tasks per DEV
  run and ±4 per PROD run, so every change is judged on several full runs, never
  on one, and never on a subset of tasks.
- **General rules only.** A fix must be a rule or check that would hold in an
  unseen workspace. Rules tuned on DEV failures once took DEV to 99% while PROD
  fell from 83.7% to 77.9%; general fixes then took PROD to 96–98%.
- **Remove what doesn't earn its place, carefully.** Every answer check is
  recorded per trial, so checks that stop firing can be counted. A rare check
  can still be the only guard for its case: one pruned check cost a task on the
  very next run and was restored.

Lessons and the full trail: [docs/experiments.md](docs/experiments.md#lessons-so-far).

## Acknowledgements

Started from the `pac1-py` sample in
[bitgn/sample-agents](https://github.com/bitgn/sample-agents).
