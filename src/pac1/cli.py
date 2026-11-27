"""Command-line entry point: `pac1 run [TASK ...] [--prod] [--model MODEL]`."""

import argparse

from connectrpc.errors import ConnectError

from pac1 import term
from pac1.config import get_settings
from pac1.harness import run_benchmark


def main() -> None:
    parser = argparse.ArgumentParser(prog="pac1")
    sub = parser.add_subparsers(dest="command", required=True)

    run = sub.add_parser("run", help="run the benchmark (all tasks, or the ones listed)")
    run.add_argument("tasks", nargs="*", help="task ids to run, e.g. t01 t03")
    run.add_argument("--prod", action="store_true", help="run against bitgn/pac1-prod")
    run.add_argument("--model", help="model id (overrides MODEL_ID)")
    run.add_argument("--effort", choices=["high", "medium", "low", "none"],
                     help="starting reasoning effort (overrides REASONING_EFFORT; default medium)")
    run.add_argument("-j", "--jobs", type=int, default=1, help="trials to run in parallel (default 1, verbose)")

    args = parser.parse_args()
    settings = get_settings(prod=args.prod, model=args.model, effort=args.effort)
    print(f"benchmark={settings.benchmark_id} model={settings.model_id} effort={settings.effort}")

    try:
        run_benchmark(settings, args.tasks, jobs=args.jobs)
    except ConnectError as exc:
        print(f"{exc.code}: {exc.message}")
    except KeyboardInterrupt:
        print(f"{term.RED}Interrupted{term.CLR}")


if __name__ == "__main__":
    main()
