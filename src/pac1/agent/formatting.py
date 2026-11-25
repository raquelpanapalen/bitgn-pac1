"""Render runtime results as compact, shell-like text for the model.

Tool output is fed back to the LLM verbatim, so tree/ls/cat/rg are rendered in
familiar shell shapes instead of protobuf JSON, prefixed with the equivalent
command so the model keeps both action and output in context.
"""

import json
import shlex

from google.protobuf.json_format import MessageToDict
from pydantic import BaseModel

from pac1.agent.schema import Req_List, Req_Read, Req_Search, Req_Tree


def _render_command(command: str, body: str) -> str:
    return f"{command}\n{body}"


def _format_tree_entry(entry, prefix: str = "", is_last: bool = True) -> list[str]:
    branch = "└── " if is_last else "├── "
    lines = [f"{prefix}{branch}{entry.name}"]
    child_prefix = f"{prefix}{'    ' if is_last else '│   '}"
    children = list(entry.children)
    for idx, child in enumerate(children):
        lines.extend(_format_tree_entry(child, prefix=child_prefix, is_last=idx == len(children) - 1))
    return lines


def format_tree(cmd: Req_Tree, result) -> str:
    root = result.root
    if not root.name:
        body = "."
    else:
        lines = [root.name]
        children = list(root.children)
        for idx, child in enumerate(children):
            lines.extend(_format_tree_entry(child, is_last=idx == len(children) - 1))
        body = "\n".join(lines)

    root_arg = cmd.root or "/"
    level_arg = f" -L {cmd.level}" if cmd.level > 0 else ""
    return _render_command(f"tree{level_arg} {root_arg}", body)


def format_list(cmd: Req_List, result) -> str:
    if not result.entries:
        body = "."
    else:
        body = "\n".join(f"{e.name}/" if e.is_dir else e.name for e in result.entries)
    return _render_command(f"ls {cmd.path}", body)


def format_read(cmd: Req_Read, result) -> str:
    if cmd.start_line > 0 or cmd.end_line > 0:
        start = cmd.start_line if cmd.start_line > 0 else 1
        end = cmd.end_line if cmd.end_line > 0 else "$"
        command = f"sed -n '{start},{end}p' {cmd.path}"
    elif cmd.number:
        command = f"cat -n {cmd.path}"
    else:
        command = f"cat {cmd.path}"
    return _render_command(command, result.content)


def format_search(cmd: Req_Search, result) -> str:
    root = shlex.quote(cmd.root or "/")
    pattern = shlex.quote(cmd.pattern)
    body = "\n".join(f"{m.path}:{m.line}:{m.line_text}" for m in result.matches)
    return _render_command(f"rg -n --no-heading -e {pattern} {root}", body)


FORMATTERS = {
    Req_Tree: format_tree,
    Req_List: format_list,
    Req_Read: format_read,
    Req_Search: format_search,
}


def format_result(cmd: BaseModel, result) -> str:
    if result is None:
        return "{}"
    formatter = FORMATTERS.get(type(cmd))
    if formatter is not None:
        return formatter(cmd, result)
    return json.dumps(MessageToDict(result), indent=2)
