"""Tools that change the vault. Every change is staged on the copy; nothing reaches
the real vault until the final answer is accepted with OUTCOME_OK."""

import re

from bitgn.vm.pcm_pb2 import DeleteRequest, MkDirRequest, MoveRequest, WriteRequest
from pydantic_ai import FunctionToolset, ModelRetry, RunContext

from pac1.agent.deps import TrialDeps, norm
from pac1.agent.tools.read import vault_call
from pac1.agent.vault import Op

write_tools: FunctionToolset[TrialDeps] = FunctionToolset()


def _plain(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip().lower()


def keep_file_ending(vault, path: str, content: str, start_line: int) -> str:
    """A whole-file rewrite of an existing file keeps that file's ending (final newline or not):
    incidental whitespace changes are never intended."""
    p = norm(path)
    if start_line or p not in vault.paths:
        return content
    old = vault.files.get(p) or ""
    if old and not old.endswith("\n") and content.endswith("\n") and old.rstrip("\n") in content:
        return content.rstrip("\n")
    if old.endswith("\n") and content and not content.endswith("\n"):
        return content + "\n"
    return content


@write_tools.tool
def write(ctx: RunContext[TrialDeps], path: str, content: str, start_line: int = 0,
          end_line: int = 0) -> str:
    """Stage writing a file (whole file, or replace a 1-based inclusive line range)."""
    what = f"write {path}" + (f" lines {start_line}-{end_line or 'end'}" if start_line else "")
    content = keep_file_ending(ctx.deps.vault, path, content, start_line)
    req = WriteRequest(path=path, content=content, start_line=start_line, end_line=end_line)
    ctx.deps.vault.stage(Op("write", req, what))
    ctx.deps.seen.add(norm(path))
    return f"staged: {what}"


@write_tools.tool
def delete(ctx: RunContext[TrialDeps], path: str, reason_quote: str) -> str:
    """Stage deleting one file. reason_quote must quote, word for word, the instruction (from the task
    or a workspace file you read) that requires this deletion."""
    quote = _plain(reason_quote)
    sources = [ctx.deps.task_text] + [ctx.deps.vault.files.get(p, "") for p in ctx.deps.read]
    if len(quote) < 8 or not any(quote in _plain(s) for s in sources):
        raise ModelRetry("reason_quote must be a word-for-word quote of the instruction that requires "
                         "this deletion, from the task or a file you read. Don't delete without one.")
    vault_call(lambda: ctx.deps.vault.read(path))
    ctx.deps.vault.stage(Op("delete", DeleteRequest(path=path), f"delete {path}"))
    return f"staged: delete {path}"


@write_tools.tool
def mkdir(ctx: RunContext[TrialDeps], path: str) -> str:
    """Stage creating a folder."""
    ctx.deps.vault.stage(Op("mkdir", MkDirRequest(path=path), f"mkdir {path}"))
    return f"staged: mkdir {path}"


@write_tools.tool
def move(ctx: RunContext[TrialDeps], from_name: str, to_name: str) -> str:
    """Stage moving or renaming a file."""
    vault_call(lambda: ctx.deps.vault.read(from_name))
    ctx.deps.vault.stage(Op("move", MoveRequest(from_name=from_name, to_name=to_name),
                            f"move {from_name} -> {to_name}"))
    return f"staged: move {from_name} -> {to_name}"


@write_tools.tool
def unstage(ctx: RunContext[TrialDeps], change_number: int) -> str:
    """Drop a staged change by its #number in the staged-changes list (numbers stay the same after a drop)."""
    op = vault_call(lambda: ctx.deps.vault.unstage(change_number))
    return f"dropped: {op.summary}\nremaining:\n{ctx.deps.vault.diff()}"
