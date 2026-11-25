"""The agent loop: ground in the workspace, then step with the model until completion."""

from bitgn.vm.pcm_connect import PcmRuntimeClientSync
from connectrpc.errors import ConnectError

from pac1 import prompts, term
from pac1.agent.formatting import format_result
from pac1.agent.llm import LLM, StepParseError
from pac1.agent.schema import ReportTaskCompletion, Req_Context, Req_Read, Req_Tree
from pac1.agent.tools import dispatch
from pac1.recorder import TrialRecorder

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


def _print_completion(done: ReportTaskCompletion, say=print) -> None:
    status = term.GREEN if done.outcome == "OUTCOME_OK" else term.YELLOW
    say(f"{status}agent {done.outcome}{term.CLR}. Summary:")
    for item in done.completed_steps_laconic:
        say(f"- {item}")
    say(f"\n{term.BLUE}AGENT SUMMARY: {done.message}{term.CLR}")
    for ref in done.grounding_refs:
        say(f"- {term.BLUE}{ref}{term.CLR}")


def run_agent(model: str, harness_url: str, task_text: str, rec: TrialRecorder, hint: str = "",
              verbose: bool = True) -> None:
    """Play one trial. Always calls rec.finish() unless an exception escapes."""
    say = print if verbose else (lambda *a, **k: None)
    llm = LLM(model)
    vm = PcmRuntimeClientSync(harness_url)
    system = system_prompt(hint)
    log: list[dict] = [{"role": "system", "content": system}]
    rec.event("system_prompt", content=system)

    for cmd in GROUNDING:
        formatted = format_result(cmd, dispatch(vm, cmd))
        say(f"{term.GREEN}AUTO{term.CLR}: {formatted}")
        rec.event("grounding", command=cmd, output=formatted)
        log.append({"role": "user", "content": formatted})

    log.append({"role": "user", "content": task_text})

    for i in range(MAX_STEPS):
        step = f"step_{i + 1}"
        say(f"Next {step}... ", end="")

        try:
            reply = llm.next_step(log)
        except StepParseError as exc:
            rec.add_attempts(exc.reply.attempts)
            rec.event("step", step=i + 1, attempts=exc.reply.attempts, next_step=None)
            say(f"{term.RED}{exc}{term.CLR}")
            rec.finish("parse_failure", error=str(exc))
            return

        rec.add_attempts(reply.attempts)
        rec.stats["steps"] += 1
        job = reply.step
        elapsed_ms = sum(a.elapsed_ms for a in reply.attempts)
        say(job.plan_remaining_steps_brief[0], f"({elapsed_ms} ms)\n  {job.function}")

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

        tool_error = None
        try:
            txt = format_result(job.function, dispatch(vm, job.function))
            say(f"{term.GREEN}OUT{term.CLR}: {txt}")
        except ConnectError as exc:
            txt = str(exc.message)
            tool_error = f"{exc.code}: {exc.message}"
            rec.stats["tool_errors"] += 1
            say(f"{term.RED}ERR {tool_error}{term.CLR}")

        rec.event("step", step=i + 1, attempts=reply.attempts, next_step=job,
                  tool=job.function.tool, tool_output=txt, tool_error=tool_error)

        if isinstance(job.function, ReportTaskCompletion):
            _print_completion(job.function, say)
            rec.stats["outcome"] = job.function.outcome
            if tool_error is None:
                rec.stats["answered"] = True
                rec.finish("answered", answer=job.function)
            else:
                rec.finish("answer_failed", answer=job.function, error=tool_error)
            return

        log.append({"role": "tool", "content": txt, "tool_call_id": step})

    rec.finish("step_limit")
