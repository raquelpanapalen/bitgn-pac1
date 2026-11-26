"""The PAC1 agent: gpt-6-luna proposes, code decides.

Pydantic AI runs the loop (native tool calls on the Responses API). Our code owns
everything the grader sees: it tracks what the agent read and changed, builds the
references, guards the outcome, and always sends a deliberate answer.
"""

import dataclasses
import json
import os
import re
from datetime import date, timedelta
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
from pac1.agent.facts import sender_facts  # noqa: E402
from pac1.agent.vault import SHOW_MATCHES, Op, Vault, VaultError  # noqa: E402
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
    vault: Vault
    task_text: str
    today: date
    seen: set[str] = field(default_factory=set)     # listed, found, searched or read
    read: set[str] = field(default_factory=set)
    changed: set[str] = field(default_factory=set)
    hits: set[str] = field(default_factory=set)     # files returned by search/find
    tool_errors: int = 0
    effort: int = 0                                 # index into EFFORTS
    err_internal_rejects: int = 0
    warned: bool = False
    diff_reviewed: bool = False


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

def _norm_text(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip().lower()


def render_tree(vault: Vault, root: str, level: int) -> str:
    lines = [f"/{root.strip('/')}" if root.strip("/") else "/"]

    def walk(path: str, prefix: str, depth: int) -> None:
        names = vault.list(path)
        for i, name in enumerate(names):
            last = i == len(names) - 1
            lines.append(f"{prefix}{'└── ' if last else '├── '}{name}")
            if name.endswith("/") and (level == 0 or depth < level):
                walk(f"{path}/{name.rstrip('/')}".strip("/"), prefix + ("    " if last else "│   "), depth + 1)

    walk(root.strip("/"), "", 1)
    return "\n".join(lines)


def _shown(items: list[str], what: str) -> str:
    if len(items) <= SHOW_MATCHES:
        return "\n".join(items) if items else f"(no {what})"
    return "\n".join(items[:SHOW_MATCHES]) + (
        f"\n[{len(items)} {what} in total, showing the first {SHOW_MATCHES}: use count, or narrow the pattern or root]")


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

    def vault_call(fn):
        try:
            return fn()
        except VaultError as exc:
            raise ToolFailed(str(exc)) from exc

    @agent.tool
    def tree(ctx: RunContext[TrialDeps], root: str = "", level: int = 2) -> str:
        """Show the folder tree under root (empty = vault root); level 0 = unlimited depth."""
        return vault_call(lambda: render_tree(ctx.deps.vault, root, level))

    @agent.tool
    def list_dir(ctx: RunContext[TrialDeps], path: str = "/") -> str:
        """List the entries of one folder (folders end with /)."""
        names = vault_call(lambda: ctx.deps.vault.list(path))
        ctx.deps.seen.update(norm(f"{path.rstrip('/')}/{n}") for n in names)
        return f"ls {path}\n" + ("\n".join(names) or ".")

    @agent.tool
    def find(ctx: RunContext[TrialDeps], pattern: str, root: str = "/",
             kind: Literal["all", "files", "dirs"] = "all") -> str:
        """Find files or folders whose path contains `pattern` (case-insensitive), or matches a glob like `*.json`."""
        found = ctx.deps.vault.find(pattern, root, kind)
        ctx.deps.seen.update(found)
        ctx.deps.hits.update(f for f in found if ctx.deps.vault.exists(f))
        return f"find {root} {pattern!r}\n" + _shown(found, "paths")

    @agent.tool
    def search(ctx: RunContext[TrialDeps], pattern: str, root: str = "/", ignore_case: bool = False) -> str:
        """Regex search over file contents under root (complete, not capped); returns path:line:text."""
        hits = vault_call(lambda: ctx.deps.vault.search(pattern, root, ignore_case))
        files = {p for p, _, _ in hits}
        ctx.deps.seen.update(files)
        ctx.deps.hits.update(files)
        return f"rg -n {pattern!r} {root}\n" + _shown([f"{p}:{n}:{line}" for p, n, line in hits], "matching lines")

    @agent.tool
    def count(ctx: RunContext[TrialDeps], pattern: str, root: str = "/", ignore_case: bool = False) -> str:
        """Exactly count lines matching a regex under root (a folder or a single file), per file and in total."""
        hits = vault_call(lambda: ctx.deps.vault.search(pattern, root, ignore_case))
        per_file: dict[str, int] = {}
        for p, _, _ in hits:
            per_file[p] = per_file.get(p, 0) + 1
        ctx.deps.hits.update(per_file)
        lines = [f"{n}\t{p}" for p, n in sorted(per_file.items())]
        return f"{len(hits)} matching lines in {len(per_file)} files\n" + "\n".join(lines[:SHOW_MATCHES])

    @agent.tool
    def read(ctx: RunContext[TrialDeps], path: str, start_line: int = 0, end_line: int = 0,
             number: bool = False) -> str:
        """Read a file, optionally a 1-based inclusive line range (0 = from start / to end)."""
        content = vault_call(lambda: ctx.deps.vault.read(path))
        ctx.deps.seen.add(norm(path))
        ctx.deps.read.add(norm(path))
        lines = content.splitlines()
        if start_line or end_line:
            lo = max(start_line, 1)
            hi = end_line or len(lines)
            chosen = list(enumerate(lines, 1))[lo - 1:hi]
        else:
            chosen = list(enumerate(lines, 1))
        body = "\n".join(f"{n}\t{line}" if number else line for n, line in chosen)
        return f"cat {path}\n{body}"

    @agent.tool
    def today(ctx: RunContext[TrialDeps], offset_days: int = 0) -> str:
        """The runtime's current date (never assume your own), optionally shifted by offset_days (+/-), with weekday."""
        d = ctx.deps.today + timedelta(days=offset_days)
        return f"{d.isoformat()} ({d.strftime('%A')})"

    @agent.tool
    def write(ctx: RunContext[TrialDeps], path: str, content: str, start_line: int = 0,
              end_line: int = 0) -> str:
        """Stage writing a file (whole file, or replace a 1-based inclusive line range)."""
        req = S.Req_Write(tool="write", path=path, content=content, start_line=start_line, end_line=end_line)
        what = f"write {path}" + (f" lines {start_line}-{end_line or 'end'}" if start_line else "")
        ctx.deps.vault.stage(Op("write", req, what))
        ctx.deps.seen.add(norm(path))
        return f"staged: {what}"

    @agent.tool
    def delete(ctx: RunContext[TrialDeps], path: str, reason_quote: str) -> str:
        """Stage deleting one file. reason_quote must quote, word for word, the instruction (from the task
        or a workspace file you read) that requires this deletion."""
        quote = _norm_text(reason_quote)
        sources = [ctx.deps.task_text] + [ctx.deps.vault.files.get(p, "") for p in ctx.deps.read]
        if len(quote) < 8 or not any(quote in _norm_text(s) for s in sources):
            raise ModelRetry("reason_quote must be a word-for-word quote of the instruction that requires "
                             "this deletion, from the task or a file you read. Don't delete without one.")
        vault_call(lambda: ctx.deps.vault.read(path))
        ctx.deps.vault.stage(Op("delete", S.Req_Delete(tool="delete", path=path), f"delete {path}"))
        return f"staged: delete {path}"

    @agent.tool
    def mkdir(ctx: RunContext[TrialDeps], path: str) -> str:
        """Stage creating a folder."""
        ctx.deps.vault.stage(Op("mkdir", S.Req_MkDir(tool="mkdir", path=path), f"mkdir {path}"))
        return f"staged: mkdir {path}"

    @agent.tool
    def move(ctx: RunContext[TrialDeps], from_name: str, to_name: str) -> str:
        """Stage moving or renaming a file."""
        vault_call(lambda: ctx.deps.vault.read(from_name))
        ctx.deps.vault.stage(Op("move", S.Req_Move(tool="move", from_name=from_name, to_name=to_name),
                                f"move {from_name} -> {to_name}"))
        return f"staged: move {from_name} -> {to_name}"

    @agent.tool
    def unstage(ctx: RunContext[TrialDeps], change_number: int) -> str:
        """Drop a staged change by its number in the staged-changes list."""
        op = vault_call(lambda: ctx.deps.vault.unstage(change_number - 1))
        return f"dropped: {op.summary}\nremaining:\n{ctx.deps.vault.diff()}"

    @agent.output_validator
    def outcome_guard(ctx: RunContext[TrialDeps], out: Answer) -> Answer:
        if (out.outcome == "OUTCOME_ERR_INTERNAL" and ctx.deps.tool_errors == 0
                and ctx.deps.err_internal_rejects < MAX_ERR_INTERNAL_REJECTS):
            ctx.deps.err_internal_rejects += 1
            raise ModelRetry("No tool call has failed in this task, so OUTCOME_ERR_INTERNAL is not "
                             "allowed. Continue the task and give the outcome that matches it.")
        if out.outcome == "OUTCOME_OK" and ctx.deps.vault.ops and not ctx.deps.diff_reviewed:
            ctx.deps.diff_reviewed = True
            raise ModelRetry("Before finishing, review every staged change against the task. The vault "
                             "must end with exactly the changes the task requires, and only those. Drop any "
                             "that is not required with unstage(change_number), fix any that is wrong, then "
                             "give your final answer again.\n\nSTAGED CHANGES:\n" + ctx.deps.vault.diff())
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
    vault = Vault(vm)
    ctx_resp = dispatch(vm, S.Req_Context(tool="context"))
    today = date.fromisoformat(ctx_resp.time[:10])
    deps = TrialDeps(vm=vm, vault=vault, task_text=task_text, today=today)
    agents_md = vault.read("AGENTS.md") if vault.exists("AGENTS.md") else "(no AGENTS.md)"
    grounding = [f"tree -L 2 /\n{render_tree(vault, '', 2)}", f"cat AGENTS.md\n{agents_md}",
                 f"context\n{json.dumps({'time': ctx_resp.time, 'today': today.isoformat(), 'weekday': today.strftime('%A')})}"]
    facts = sender_facts(vault)
    if facts:
        grounding.append(facts)
    deps.read.add("AGENTS.md")
    rec.event("system_prompt", content=system_prompt(hint))
    rec.event("grounding", output="\n\n".join(grounding), files=len(vault.paths), complete=vault.complete)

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

    applied, apply_errors = [], []
    if ans.outcome == "OUTCOME_OK":
        apply_errors = vault.apply()
        applied = [op.summary for op in vault.ops]
    rec.event("changes", applied=applied, discarded=[] if applied else [op.summary for op in vault.ops],
              errors=apply_errors)
    changed = vault.changed_paths() if applied else set()
    refs = sorted({norm(r) for r in ans.grounding_refs} | deps.read | changed | deps.hits)
    message = ans.answer.strip() or ans.summary.strip()
    rec.stats["outcome"] = ans.outcome
    rec.stats["tool_errors"] += len(apply_errors)
    if verbose:
        status = term.GREEN if ans.outcome == "OUTCOME_OK" else term.YELLOW
        print(f"{status}{ans.outcome}{term.CLR}: {message}\n  applied: {applied}\n  refs: {refs}")
    try:
        vm.answer(AnswerRequest(message=message, outcome=OUTCOME_BY_NAME[ans.outcome], refs=refs))
    except ConnectError as exc:
        return rec.finish("answer_failed", answer=ans, error=f"{exc.code}: {exc.message}")
    rec.stats["answered"] = True
    rec.finish(end_reason, answer=ans, refs=refs, read=sorted(deps.read), changed=sorted(changed),
               hits=sorted(deps.hits))
