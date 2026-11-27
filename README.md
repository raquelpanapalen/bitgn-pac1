# PAC1 agent

Agent for the [BitGN PAC1](https://bitgn.com/start/PAC) benchmark, based on
the `pac1-py` sample from https://github.com/bitgn/sample-agents.

## Setup

```bash
uv sync
```

Create a `.env` file in the project root (it is gitignored):

```
BITGN_API_KEY=...
OPENAI_API_KEY=...
BENCHMARK_ID=bitgn/pac1-dev   # optional, dev is the default
MODEL_ID=gpt-6-luna           # optional, gpt-6-luna is the default
REASONING_EFFORT=medium       # optional: high, medium (default), low, none
```

## Running

```bash
uv run pac1 run t01            # one task (smoke test)
uv run pac1 run                # all tasks on dev
uv run pac1 run --model gpt-X  # override the model
uv run pac1 run --effort low   # override the starting reasoning effort
uv run pac1 run -j 8            # 8 trials in parallel (one line per trial)
uv run pac1 run --prod         # blind PROD run
make test                      # offline tests
```

Results: https://bitgn.com/me/runs

## How the agent works

gpt-6-luna proposes, code decides. Pydantic AI runs the loop with native tool calls;
our code owns everything the grader sees.

- The vault is copied into memory at the start of each trial; search and counts are exact.
- Changes are staged on the copy and applied only after an accepted `OUTCOME_OK` answer.
- Deletes need a verified, word-for-word quote of the instruction that requires them.
- References are built by code from what the agent read, changed and found.
- Sender facts (known contact, lookalike, unknown) are computed in code.
- Every trial ends with a deliberate answer (capped replies retried with less reasoning,
  made-up internal errors refused, a "report now" fallback).

Experiments and their results: `docs/experiments.md` (short log: `wayfinder/assets/experiment-log.md`);
design and architecture: `docs/technical-report.md`.

## Layout

```
src/pac1/
  cli.py, config.py     entry point, settings from env / .env
  harness.py            BitGN run/trial lifecycle, parallel trials, scoring
  recorder.py           per-run records under runs/
  prompts/system.md     the agent's instructions and outcome policy
  agent/
    trial.py            one trial: ground, solve, apply changes, answer
    agent.py            assembles the Pydantic AI agent
    deps.py             per-trial state (TrialDeps)
    answer.py           Answer model, answer checks, BitGN answer request
    hooks.py            answer guarantee around model requests and tool errors
    tools/read.py       tree, list_dir, find, search, count, read, today
    tools/write.py      write, delete, mkdir, move, unstage (all staged)
    grounding.py        vault tree, rules files, date, sender facts
    vault.py            in-memory vault copy and staging
    facts.py            message facts computed in code (senders, codes)
    settings.py         limits, default model and reasoning effort
tests/                  offline tests (no API calls)
wayfinder/              planning map, tickets, experiment log
```
