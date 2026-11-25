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
MODEL_ID=gpt-4.1-2025-04-14   # optional
```

## Running

```bash
uv run pac1 run t01            # one task (smoke test)
uv run pac1 run                # all tasks on dev
uv run pac1 run --model gpt-X  # override the model
uv run pac1 run -j 8            # 8 trials in parallel (one line per trial)
uv run pac1 run --prod         # blind PROD run
make test                      # offline tests
```

Results: https://bitgn.com/me/runs

## Layout

```
src/pac1/
  cli.py          entry point
  config.py       settings from env / .env
  harness.py      BitGN run/trial lifecycle and scoring
  agent/
    loop.py       agent loop (grounding + step loop)
    schema.py     tool schema the model fills in
    tools.py      executes tools against the PCM runtime
    formatting.py shell-like rendering of tool results
    llm.py        model provider wrapper
  prompts/
    system.md     system prompt
tests/            offline tests
```
