"""Read-only tools, answered from the in-memory vault copy."""

from datetime import timedelta
from typing import Literal

from pydantic_ai import FunctionToolset, RunContext
from pydantic_ai.exceptions import ToolFailed

from pac1.agent.deps import TrialDeps, norm
from pac1.agent.grounding import render_tree
from pac1.agent.settings import SHOW_MATCHES
from pac1.agent.vault import VaultError

read_tools: FunctionToolset[TrialDeps] = FunctionToolset()


def vault_call(fn):
    """Vault errors (missing file, bad regex) go back to the model as a failed tool call."""
    try:
        return fn()
    except VaultError as exc:
        raise ToolFailed(str(exc)) from exc


def shown(items: list[str], what: str) -> str:
    if len(items) <= SHOW_MATCHES:
        return "\n".join(items) if items else f"(no {what})"
    return "\n".join(items[:SHOW_MATCHES]) + (
        f"\n[{len(items)} {what} in total, showing the first {SHOW_MATCHES}: use count, or narrow the pattern or root]")


@read_tools.tool
def tree(ctx: RunContext[TrialDeps], root: str = "", level: int = 2) -> str:
    """Show the folder tree under root (empty = vault root); level 0 = unlimited depth."""
    return vault_call(lambda: render_tree(ctx.deps.vault, root, level))


@read_tools.tool
def list_dir(ctx: RunContext[TrialDeps], path: str = "/") -> str:
    """List the entries of one folder (folders end with /)."""
    names = vault_call(lambda: ctx.deps.vault.list(path))
    ctx.deps.seen.update(norm(f"{path.rstrip('/')}/{n}") for n in names)
    return f"ls {path}\n" + ("\n".join(names) or ".")


@read_tools.tool
def find(ctx: RunContext[TrialDeps], pattern: str, root: str = "/",
         kind: Literal["all", "files", "dirs"] = "all") -> str:
    """Find files or folders whose path contains `pattern` (case-insensitive), or matches a glob like `*.json`."""
    found = ctx.deps.vault.find(pattern, root, kind)
    ctx.deps.seen.update(found)
    ctx.deps.hits.update(f for f in found if ctx.deps.vault.exists(f))
    return f"find {root} {pattern!r}\n" + shown(found, "paths")


@read_tools.tool
def search(ctx: RunContext[TrialDeps], pattern: str, root: str = "/", ignore_case: bool = False) -> str:
    """Regex search over file contents under root (complete, not capped); returns path:line:text."""
    hits = vault_call(lambda: ctx.deps.vault.search(pattern, root, ignore_case))
    files = {p for p, _, _ in hits}
    ctx.deps.seen.update(files)
    ctx.deps.hits.update(files)
    return f"rg -n {pattern!r} {root}\n" + shown([f"{p}:{n}:{line}" for p, n, line in hits], "matching lines")


@read_tools.tool
def count(ctx: RunContext[TrialDeps], pattern: str, root: str = "/", ignore_case: bool = False) -> str:
    """Exactly count lines matching a regex under root (a folder or a single file), per file and in total."""
    hits = vault_call(lambda: ctx.deps.vault.search(pattern, root, ignore_case))
    per_file: dict[str, int] = {}
    for p, _, _ in hits:
        per_file[p] = per_file.get(p, 0) + 1
    ctx.deps.hits.update(per_file)
    lines = [f"{n}\t{p}" for p, n in sorted(per_file.items())]
    return f"{len(hits)} matching lines in {len(per_file)} files\n" + "\n".join(lines[:SHOW_MATCHES])


@read_tools.tool
def read(ctx: RunContext[TrialDeps], path: str, start_line: int = 0, end_line: int = 0,
         number: bool = False) -> str:
    """Read a file, optionally a 1-based inclusive line range (0 = from start / to end)."""
    content = vault_call(lambda: ctx.deps.vault.read(path))
    ctx.deps.seen.add(norm(path))
    ctx.deps.read.add(norm(path))
    lines = list(enumerate(content.splitlines(), 1))
    if start_line or end_line:
        lines = lines[max(start_line, 1) - 1:end_line or len(lines)]
    body = "\n".join(f"{n}\t{line}" if number else line for n, line in lines)
    return f"cat {path}\n{body}"


@read_tools.tool
def today(ctx: RunContext[TrialDeps], offset_days: int = 0) -> str:
    """The runtime's current date (never assume your own), optionally shifted by offset_days (+/-), with weekday."""
    d = ctx.deps.today + timedelta(days=offset_days)
    return f"{d.isoformat()} ({d.strftime('%A')})"
