"""One trial, start to finish: luna proposes, code decides.

Load the vault copy, ground the model, let it solve the task, then let code decide
what reaches the grader: staged changes only after an accepted OK answer, refs
built from what was actually read, changed and found, and always a final answer.
"""

from datetime import date

from bitgn.vm.pcm_connect import PcmRuntimeClientSync
from bitgn.vm.pcm_pb2 import ContextRequest
from connectrpc.errors import ConnectError
from pydantic_ai import UsageLimits, capture_run_messages
from pydantic_ai.exceptions import AgentRunError
from pydantic_ai.messages import TextPart, ToolCallPart, ToolReturnPart

from pac1 import term
from pac1.agent.agent import build_agent, build_reporter
from pac1.agent.answer import Answer, to_request
from pac1.agent.deps import TrialDeps
from pac1.agent.facts import message_facts
from pac1.agent.grounding import grounding
from pac1.agent.settings import ESCALATE_MODEL, MAX_STEPS
from pac1.agent.vault import Vault
from pac1.prompts import system_prompt
from pac1.recorder import TrialRecorder


def transcript(messages) -> str:
    """Compact text of what the agent did."""
    lines = []
    for m in messages:
        for p in getattr(m, "parts", []):
            if isinstance(p, ToolCallPart):
                lines.append(f"CALL {p.tool_name} {p.args_as_json_str()[:300]}")
            elif isinstance(p, ToolReturnPart):
                lines.append(f"RESULT {str(p.content)[:600]}")
            elif isinstance(p, TextPart) and p.content.strip():
                lines.append(f"NOTE {p.content[:300]}")
    return "\n".join(lines[-80:])


def report_now(model: str, hint: str, task_text: str, messages) -> Answer:
    prompt = (f"TASK:\n{task_text}\n\nWHAT HAS BEEN DONE SO FAR:\n{transcript(messages)}\n\n"
              "Stop working. Give your final answer now, based only on what has been done.")
    return build_reporter(model, hint).run_sync(prompt).output


def solve(model: str, hint: str, prompt: str, deps: TrialDeps, rec: TrialRecorder,
          verbose: bool) -> tuple[Answer, str]:
    """One full attempt with one model. Changes stay staged on deps.vault."""
    agent = build_agent(model, hint)
    with capture_run_messages() as messages:
        try:
            with agent.parallel_tool_call_execution_mode("sequential"):
                res = agent.run_sync(prompt, deps=deps, usage_limits=UsageLimits(request_limit=MAX_STEPS))
            rec.add_messages(model, res.all_messages())
            return res.output, "answered"
        except AgentRunError as exc:  # step limit, unrecoverable reply, retries exhausted
            rec.add_messages(model, messages)
            rec.event("agent_error", model=model, error=repr(exc))
            if verbose:
                print(f"{term.YELLOW}agent stopped ({type(exc).__name__}); reporting now{term.CLR}")
            return report_now(model, hint, deps.task_text, messages), "reported_now"


def run_agent(model: str, harness_url: str, task_text: str, rec: TrialRecorder, hint: str = "",
              verbose: bool = True) -> None:
    vm = PcmRuntimeClientSync(harness_url)
    vault = Vault(vm)
    runtime_time = vm.context(ContextRequest()).time
    today = date.fromisoformat(runtime_time[:10])
    messages = message_facts(vault)
    context, inlined = grounding(vault, runtime_time, today, messages)
    rec.event("system_prompt", content=system_prompt(hint))
    rec.event("grounding", output=context, files=len(vault.paths), complete=vault.complete)

    prompt = f"{context}\n\n{task_text}"
    deps = TrialDeps(vm=vm, vault=vault, task_text=task_text, today=today, messages=messages, read=set(inlined))
    ans, end_reason = solve(model, hint, prompt, deps, rec, verbose)

    # Cheap first, strong when in doubt: nothing has been applied yet, so a non-OK
    # answer can be re-solved by the stronger model from the untouched copy.
    if ESCALATE_MODEL and ESCALATE_MODEL != model and ans.outcome != "OUTCOME_OK":
        rec.event("escalate", to_model=ESCALATE_MODEL, first_answer=ans,
                  discarded=[op.summary for op in vault.ops])
        if verbose:
            print(f"{term.YELLOW}{model} said {ans.outcome}; re-solving with {ESCALATE_MODEL}{term.CLR}")
        vault.reset()
        deps = TrialDeps(vm=vm, vault=vault, task_text=task_text, today=today, messages=messages, read=set(inlined))
        ans, end_reason = solve(ESCALATE_MODEL, hint, prompt, deps, rec, verbose)
        end_reason += "_escalated"

    # Code decides what reaches the vault: staged changes only after an OK answer.
    applied, errors = [], []
    if ans.outcome == "OUTCOME_OK":
        errors = vault.apply()
        applied = [op.summary for op in vault.ops]
    rec.event("changes", applied=applied, discarded=[] if applied else [op.summary for op in vault.ops],
              errors=errors)
    changed = vault.changed_paths() if applied else set()
    request = to_request(ans, deps, changed)
    rec.stats["outcome"] = ans.outcome
    rec.stats["tool_errors"] += len(errors)
    if verbose:
        status = term.GREEN if ans.outcome == "OUTCOME_OK" else term.YELLOW
        print(f"{status}{ans.outcome}{term.CLR}: {request.message}\n  applied: {applied}\n  refs: {list(request.refs)}")
    try:
        vm.answer(request)
    except ConnectError as exc:
        return rec.finish("answer_failed", answer=ans, error=f"{exc.code}: {exc.message}")
    rec.stats["answered"] = True
    rec.finish(end_reason, answer=ans, refs=list(request.refs), read=sorted(deps.read),
               changed=sorted(changed), hits=sorted(deps.hits), checks=deps.checks)
