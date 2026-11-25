"""BitGN control plane: start a run, play each trial, submit, report scores."""

import textwrap

from bitgn.harness_connect import HarnessServiceClientSync
from bitgn.harness_pb2 import (
    TRIAL_STATE_DONE,
    EndTrialRequest,
    EvalPolicy,
    GetBenchmarkRequest,
    StartRunRequest,
    StartTrialRequest,
    StatusRequest,
    SubmitRunRequest,
)

from pac1 import term
from pac1.agent import run_agent
from pac1.config import Settings

RUN_NAME = "SGR NextStep Sample"


def _print_results(result) -> None:
    if not result.score_available:
        print(f"\n{term.RED}Score is not available. Results are sealed and will be revealed later{term.CLR}\n")
        return

    print(f"FINAL SCORE: {result.score:0.2f}")
    incomplete = 0
    for t in result.trials:
        if t.state != TRIAL_STATE_DONE:
            incomplete += 1  # filtered-out tasks
            continue
        style = term.GREEN if t.score == 1 else term.RED
        explain = "\n" + textwrap.indent("\n".join(t.score_detail), "  ") + "\n"
        print(f"- {t.task_id}: {style}Score: {t.score:0.2f}{term.CLR}{explain}".strip("\n "))

    if incomplete:
        print(f"{term.RED}incomplete trials: {incomplete}{term.CLR}")


def run_benchmark(settings: Settings, task_filter: list[str]) -> None:
    client = HarnessServiceClientSync(settings.bitgn_url)

    print("Connecting to BitGN", client.status(StatusRequest()))
    bench = client.get_benchmark(GetBenchmarkRequest(benchmark_id=settings.benchmark_id))
    print(
        f"{EvalPolicy.Name(bench.policy)} benchmark: {bench.benchmark_id} "
        f"with {len(bench.tasks)} tasks.\n{term.GREEN}{bench.description}{term.CLR}"
    )

    run = client.start_run(StartRunRequest(
        name=RUN_NAME,
        benchmark_id=settings.benchmark_id,
        api_key=settings.bitgn_api_key,
    ))

    try:
        for trial_id in run.trial_ids:
            t = client.start_trial(StartTrialRequest(trial_id=trial_id))
            if task_filter and t.task_id not in task_filter:
                continue

            print(f"{'=' * 30} Starting task: {t.task_id} {'=' * 30}")
            print(f"{term.BLUE}{t.instruction}{term.CLR}\n{'-' * 80}")

            try:
                run_agent(settings.model_id, t.harness_url, t.instruction, settings.hint)
            except Exception as exc:
                print(exc)

            client.end_trial(EndTrialRequest(trial_id=t.trial_id))
    finally:
        print(f"\n{term.GREEN}>>>> Submitting run... <<<<{term.CLR}")
        _print_results(client.submit_run(SubmitRunRequest(run_id=run.run_id, force=True)))
