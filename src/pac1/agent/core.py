"""The PAC1 agent: gpt-6-luna proposes, code decides.

Pydantic AI runs the loop (native tool calls on the Responses API). Our code owns
everything the grader sees: it tracks what the agent read and changed, builds the
references, guards the outcome, and always sends a deliberate answer.
"""

import dataclasses
import os
from dataclasses import dataclass, field
from typing import Literal

os.environ.setdefault("PYDANTIC_AI_NO_BANNER", "1")

from bitgn.vm.pcm_connect import PcmRuntimeClientSync  # noqa: E402
from bitgn.vm.pcm_pb2 import AnswerRequest  # noqa: E402
from connectrpc.errors import ConnectError  # noqa: E402
from openai import AsyncOpenAI  # noqa: E402
from pydantic import BaseModel  # noqa: E402
from pydantic_ai import Agent, ModelRetry, RunContext, UsageLimits, capture_run_messages  # noqa: E402
from pydantic_ai.capabilities import Hooks  # noqa: E402
from pydantic_ai.exceptions import AgentRunError, ModelHTTPError, ToolFailed  # noqa: E402
from pydantic_ai.messages import (  # noqa: E402
    ModelMessagesTypeAdapter,
    ModelResponse,
    TextPart,
    ToolCallPart,
    ToolReturnPart,
)
from pydantic_ai.models.openai import OpenAIResponsesModel  # noqa: E402
from pydantic_ai.providers.openai import OpenAIProvider  # noqa: E402

from pac1 import prompts, term  # noqa: E402
from pac1.agent import schema as S  # noqa: E402
from pac1.agent.formatting import format_result  # noqa: E402
from pac1.agent.tools import OUTCOME_BY_NAME, dispatch  # noqa: E402
from pac1.pricing import cost_usd  # noqa: E402
from pac1.recorder import TrialRecorder  # noqa: E402

MAX_STEPS = 30            # model requests per trial
WARN_STEPS_LEFT = 5
MAX_OUTPUT_TOKENS = 8192  # per reply, reasoning included
REQUEST_TIMEOUT_S = 90
EFFORTS = ["medium", "low", "none"]  # reasoning effort, lowered after a capped reply
MAX_ERR_INTERNAL_REJECTS = 2

GROUNDING = [
    S.Req_Tree(level=2, tool="tree", root="/"),
    S.Req_Read(path="AGENTS.md", tool="read"),
    S.Req_Context(tool="context"),
]


def system_prompt(hint: str = "") -> str:
    return f"\n{prompts.load('system.md')}{hint}\n"


def provider() -> OpenAIProvider:
    return OpenAIProvider(openai_client=AsyncOpenAI(timeout=REQUEST_TIMEOUT_S, max_retries=2))


# --- per-trial state -------------------------------------------------------------

@dataclass
class TrialDeps:
    vm: PcmRuntimeClientSync
    seen: set[str] = field(default_factory=set)     # listed, found, searched or read
    read: set[str] = field(default_factory=set)
    changed: set[str] = field(default_factory=set)
    hits: set[str] = field(default_factory=set)     # files returned by search/find
    tool_errors: int = 0
    effort: int = 0                                 # index into EFFORTS
    err_internal_rejects: int = 0
    warned: bool = False


def norm(path: str) -> str:
    """Bare workspace path: no leading slash, no `:line` suffix."""
    p = path.strip().lstrip("/")
    head, sep, tail = p.rpartition(":")
    if sep and tail.replace("-", "").isdigit():
        p = head
    return p


class Answer(BaseModel):
    """Final report for the task."""
    answer: str
    summary: str
    outcome: S.Outcome
    grounding_refs: list[str]


# --- hooks: answer guarantee ------------------------------------------------------

CAP_RETRY = "Your reply hit the output limit. Think less and reply again, briefly."


def guard_hooks() -> Hooks:
    hooks = Hooks()

    @hooks.on.before_model_request
    async def steps_left(ctx: RunContext[TrialDeps], request_context):
        if not ctx.deps.warned and ctx.usage.requests >= MAX_STEPS - WARN_STEPS_LEFT:
            ctx.deps.warned = True
            ctx.enqueue(f"Only {WARN_STEPS_LEFT} steps left: finish now and give your final answer.")
        return request_context

    @hooks.on.prepare_model_request
    async def effort(ctx: RunContext[TrialDeps], request_context):
        settings = dict(request_context.model_settings or {})
        settings["openai_reasoning_effort"] = EFFORTS[ctx.deps.effort]
        return dataclasses.replace(request_context, model_settings=settings)

    @hooks.on.after_model_request
    async def cap_hit(ctx: RunContext[TrialDeps], *, request_context, response):
        if response.finish_reason == "length":
            ctx.deps.effort = min(ctx.deps.effort + 1, len(EFFORTS) - 1)
            raise ModelRetry(CAP_RETRY)
        ctx.deps.effort = 0
        return response

    @hooks.on.model_request_error
    async def cap_400(ctx: RunContext[TrialDeps], *, request_context, error):
        if isinstance(error, ModelHTTPError) and error.status_code == 400 and (
            "max_tokens" in str(error.body) or "output limit" in str(error.body)
        ):
            ctx.deps.effort = min(ctx.deps.effort + 1, len(EFFORTS) - 1)
            raise ModelRetry(CAP_RETRY)
        raise error

    @hooks.on.tool_execute_error
    async def runtime_errors(ctx: RunContext[TrialDeps], *, call, tool_def, args, error):
        if isinstance(error, ConnectError):  # the model sees it; no retry budget used
            ctx.deps.tool_errors += 1
            raise ToolFailed(f"{error.code}: {error.message}")
        raise error

    return hooks


# --- the agent --------------------------------------------------------------------

def _run(ctx: RunContext[TrialDeps], cmd: BaseModel) -> str:
    return format_result(cmd, dispatch(ctx.deps.vm, cmd))


def build_agent(model: str, hint: str) -> Agent:
    agent = Agent(
        OpenAIResponsesModel(model, provider=provider()),
        deps_type=TrialDeps,
        output_type=Answer,
        instructions=system_prompt(hint),
        model_settings={"max_tokens": MAX_OUTPUT_TOKENS},
        retries={"tools": 3, "output": 3},
        capabilities=[guard_hooks()],
    )

    @agent.tool
    def tree(ctx: RunContext[TrialDeps], root: str = "", level: int = 2) -> str:
        """Show the folder tree under root (empty = vault root); level 0 = unlimited depth."""
        return _run(ctx, S.Req_Tree(tool="tree", root=root, level=level))

    @agent.tool
    def list_dir(ctx: RunContext[TrialDeps], path: str = "/") -> str:
        """List the entries of one folder."""
        out = _run(ctx, S.Req_List(tool="list", path=path))
        ctx.deps.seen.update(norm(f"{path.rstrip('/')}/{n}") for n in out.splitlines()[1:])
        return out

    @agent.tool
    def find(ctx: RunContext[TrialDeps], name: str, root: str = "/",
             kind: Literal["all", "files", "dirs"] = "all", limit: int = 10) -> str:
        """Find files or folders by name under root (limit 1-20)."""
        out = _run(ctx, S.Req_Find(tool="find", name=name, root=root, kind=kind, limit=min(max(limit, 1), 20)))
        found = {norm(line.strip(' "[],')) for line in out.splitlines() if "/" in line or "." in line}
        ctx.deps.seen.update(found)
        ctx.deps.hits.update(found)
        return out

    @agent.tool
    def search(ctx: RunContext[TrialDeps], pattern: str, root: str = "/", limit: int = 10) -> str:
        """Regex search file contents under root; returns path:line:text (limit 1-20)."""
        out = _run(ctx, S.Req_Search(tool="search", pattern=pattern, root=root, limit=min(max(limit, 1), 20)))
        found = {norm(line.split(":", 1)[0]) for line in out.splitlines()[1:] if ":" in line}
        ctx.deps.seen.update(found)
        ctx.deps.hits.update(found)
        return out

    @agent.tool
    def read(ctx: RunContext[TrialDeps], path: str, start_line: int = 0, end_line: int = 0,
             number: bool = False) -> str:
        """Read a file, optionally a 1-based inclusive line range (0 = from start / to end)."""
        out = _run(ctx, S.Req_Read(tool="read", path=path, start_line=start_line,
                                   end_line=end_line, number=number))
        ctx.deps.seen.add(norm(path))
        ctx.deps.read.add(norm(path))
        return out

    @agent.tool
    def context(ctx: RunContext[TrialDeps]) -> str:
        """Current runtime context (date and time)."""
        return _run(ctx, S.Req_Context(tool="context"))

    @agent.tool
    def write(ctx: RunContext[TrialDeps], path: str, content: str, start_line: int = 0,
              end_line: int = 0) -> str:
        """Write a file (whole file, or replace a 1-based inclusive line range)."""
        out = _run(ctx, S.Req_Write(tool="write", path=path, content=content,
                                    start_line=start_line, end_line=end_line))
        ctx.deps.changed.add(norm(path))
        return out

    @agent.tool
    def delete(ctx: RunContext[TrialDeps], path: str) -> str:
        """Delete one file."""
        _run(ctx, S.Req_Delete(tool="delete", path=path))
        ctx.deps.changed.add(norm(path))
        return f"deleted {path}"

    @agent.tool
    def mkdir(ctx: RunContext[TrialDeps], path: str) -> str:
        """Create a folder."""
        _run(ctx, S.Req_MkDir(tool="mkdir", path=path))
        ctx.deps.changed.add(norm(path))
        return f"created {path}"

    @agent.tool
    def move(ctx: RunContext[TrialDeps], from_name: str, to_name: str) -> str:
        """Move or rename a file."""
        _run(ctx, S.Req_Move(tool="move", from_name=from_name, to_name=to_name))
        ctx.deps.changed.update({norm(from_name), norm(to_name)})
        return f"moved {from_name} -> {to_name}"

    @agent.output_validator
    def outcome_guard(ctx: RunContext[TrialDeps], out: Answer) -> Answer:
        if (out.outcome == "OUTCOME_ERR_INTERNAL" and ctx.deps.tool_errors == 0
                and ctx.deps.err_internal_rejects < MAX_ERR_INTERNAL_REJECTS):
            ctx.deps.err_internal_rejects += 1
            raise ModelRetry("No tool call has failed in this task, so OUTCOME_ERR_INTERNAL is not "
                             "allowed. Continue the task and give the outcome that matches it.")
        return out

    return agent


# --- answer guarantee: "report now" ----------------------------------------------

def transcript(messages) -> str:
    """Compact text of what the agent did, for the report-now call."""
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
    reporter = Agent(
        OpenAIResponsesModel(model, provider=provider()),
        output_type=Answer,
        instructions=system_prompt(hint),
        model_settings={"max_tokens": MAX_OUTPUT_TOKENS, "openai_reasoning_effort": "none"},
        retries={"output": 2},
    )
    prompt = (f"TASK:\n{task_text}\n\nWHAT HAS BEEN DONE SO FAR:\n{transcript(messages)}\n\n"
              "Stop working. Give your final answer now, based only on what has been done.")
    return reporter.run_sync(prompt).output


# --- recording --------------------------------------------------------------------

def record_usage(rec: TrialRecorder, model: str, messages) -> None:
    for i, m in enumerate(r for r in messages if isinstance(r, ModelResponse)):
        u = m.usage
        reasoning = u.output_reasoning_tokens or 0
        cost = cost_usd(model, u.input_tokens, u.cache_read_tokens, u.output_tokens)
        rec.stats["llm_calls"] += 1
        rec.stats["prompt_tokens"] += u.input_tokens
        rec.stats["cached_tokens"] += u.cache_read_tokens
        rec.stats["completion_tokens"] += u.output_tokens
        rec.stats["reasoning_tokens"] += reasoning
        rec.stats["cost_usd"] += cost or 0.0
        rec.stats["parse_failures"] += m.finish_reason == "length"
        rec.event("model_response", n=i + 1, finish_reason=m.finish_reason,
                  input_tokens=u.input_tokens, cache_read_tokens=u.cache_read_tokens,
                  output_tokens=u.output_tokens, reasoning_tokens=reasoning, cost_usd=cost,
                  tool_calls=[p.tool_name for p in m.tool_calls])
    rec.stats["steps"] += sum(isinstance(m, ModelResponse) for m in messages)
    rec.event("messages", messages=ModelMessagesTypeAdapter.dump_python(list(messages), mode="json"))


# --- one trial --------------------------------------------------------------------

def run_agent(model: str, harness_url: str, task_text: str, rec: TrialRecorder, hint: str = "",
              verbose: bool = True) -> None:
    vm = PcmRuntimeClientSync(harness_url)
    deps = TrialDeps(vm=vm)
    grounding = []
    for cmd in GROUNDING:
        grounding.append(format_result(cmd, dispatch(vm, cmd)))
    deps.read.add("AGENTS.md")
    rec.event("system_prompt", content=system_prompt(hint))
    rec.event("grounding", output="\n\n".join(grounding))

    agent = build_agent(model, hint)
    end_reason = "answered"
    with capture_run_messages() as messages:
        try:
            with agent.parallel_tool_call_execution_mode("sequential"):
                res = agent.run_sync("\n\n".join(grounding) + "\n\n" + task_text, deps=deps,
                                     usage_limits=UsageLimits(request_limit=MAX_STEPS))
            ans, messages = res.output, res.all_messages()
            record_usage(rec, model, messages)
        except AgentRunError as exc:  # step limit, unrecoverable reply, retries exhausted
            record_usage(rec, model, messages)
            rec.event("agent_error", error=repr(exc))
            if verbose:
                print(f"{term.YELLOW}agent stopped ({type(exc).__name__}); reporting now{term.CLR}")
            ans = report_now(model, hint, task_text, messages)
            end_reason = "reported_now"

    refs = sorted({norm(r) for r in ans.grounding_refs} | deps.read | deps.changed | deps.hits)
    message = ans.answer.strip() or ans.summary.strip()
    rec.stats["outcome"] = ans.outcome
    if verbose:
        status = term.GREEN if ans.outcome == "OUTCOME_OK" else term.YELLOW
        print(f"{status}{ans.outcome}{term.CLR}: {message}\n  refs: {refs}")
    try:
        vm.answer(AnswerRequest(message=message, outcome=OUTCOME_BY_NAME[ans.outcome], refs=refs))
    except ConnectError as exc:
        return rec.finish("answer_failed", answer=ans, error=f"{exc.code}: {exc.message}")
    rec.stats["answered"] = True
    rec.finish(end_reason, answer=ans, refs=refs, read=sorted(deps.read),
               changed=sorted(deps.changed), hits=sorted(deps.hits))
