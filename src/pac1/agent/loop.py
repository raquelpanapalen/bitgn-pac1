"""The agent loop: ground in the workspace, then step with the model until completion."""

import time

from bitgn.vm.pcm_connect import PcmRuntimeClientSync
from connectrpc.errors import ConnectError

from pac1 import prompts, term
from pac1.agent.formatting import format_result
from pac1.agent.llm import LLM
from pac1.agent.schema import ReportTaskCompletion, Req_Context, Req_Read, Req_Tree
from pac1.agent.tools import dispatch

MAX_STEPS = 30

# Run before the task text so the shared prefix is prompt-cached and the agent
# always starts grounded in the workspace layout and rules.
GROUNDING = [
    Req_Tree(level=2, tool="tree", root="/"),
    Req_Read(path="AGENTS.md", tool="read"),
    Req_Context(tool="context"),
]


def system_prompt(hint: str = "") -> str:
    return f"\n{prompts.load('system.md')}{hint}\n"


def _print_completion(done: ReportTaskCompletion) -> None:
    status = term.GREEN if done.outcome == "OUTCOME_OK" else term.YELLOW
    print(f"{status}agent {done.outcome}{term.CLR}. Summary:")
    for item in done.completed_steps_laconic:
        print(f"- {item}")
    print(f"\n{term.BLUE}AGENT SUMMARY: {done.message}{term.CLR}")
    for ref in done.grounding_refs:
        print(f"- {term.BLUE}{ref}{term.CLR}")


def run_agent(model: str, harness_url: str, task_text: str, hint: str = "") -> None:
    llm = LLM(model)
    vm = PcmRuntimeClientSync(harness_url)
    log: list[dict] = [{"role": "system", "content": system_prompt(hint)}]

    for cmd in GROUNDING:
        formatted = format_result(cmd, dispatch(vm, cmd))
        print(f"{term.GREEN}AUTO{term.CLR}: {formatted}")
        log.append({"role": "user", "content": formatted})

    log.append({"role": "user", "content": task_text})

    for i in range(MAX_STEPS):
        step = f"step_{i + 1}"
        print(f"Next {step}... ", end="")

        started = time.time()
        job = llm.next_step(log)
        elapsed_ms = int((time.time() - started) * 1000)

        print(job.plan_remaining_steps_brief[0], f"({elapsed_ms} ms)\n  {job.function}")

        log.append({
            "role": "assistant",
            "content": job.plan_remaining_steps_brief[0],
            "tool_calls": [{
                "type": "function",
                "id": step,
                "function": {
                    "name": job.function.__class__.__name__,
                    "arguments": job.function.model_dump_json(),
                },
            }],
        })

        try:
            txt = format_result(job.function, dispatch(vm, job.function))
            print(f"{term.GREEN}OUT{term.CLR}: {txt}")
        except ConnectError as exc:
            txt = str(exc.message)
            print(f"{term.RED}ERR {exc.code}: {exc.message}{term.CLR}")

        if isinstance(job.function, ReportTaskCompletion):
            _print_completion(job.function)
            break

        log.append({"role": "tool", "content": txt, "tool_call_id": step})
