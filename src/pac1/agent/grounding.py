"""What the model sees before the task: the vault layout, its rules, the date and
the sender facts computed in code."""

import json
from datetime import date

from pac1.agent.facts import MessageFacts, render_sender_facts
from pac1.agent.vault import Vault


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


def rules_files(vault: Vault) -> tuple[str | None, list[str], list[str]]:
    """(root rules file, rules files to inline from intake folders, other nested rules files).

    The name's case is a convention, not a contract: AGENTS.md, AGENTS.MD and agents.md all count.
    """
    found = sorted(p for p in vault.paths if p.rsplit("/", 1)[-1].lower() == "agents.md")
    root = next((p for p in found if "/" not in p), None)
    nested = [p for p in found if "/" in p]
    inbox = [p for p in nested if p.count("/") == 1 and "inbox" in p.split("/", 1)[0].lower()]
    return root, inbox, [p for p in nested if p not in inbox]


def grounding(vault: Vault, runtime_time: str, today: date,
              messages: list[MessageFacts]) -> tuple[str, list[str]]:
    """The context text, and the rules files it inlined (they count as read)."""
    root, inbox_rules, other_rules = rules_files(vault)
    context = {"time": runtime_time, "today": today.isoformat(), "weekday": today.strftime("%A")}
    parts = [f"tree -L 2 /\n{render_tree(vault, '', 2)}"]
    parts.append(f"cat {root}\n{vault.read(root)}" if root else "(no root rules file such as AGENTS.md)")
    parts += [f"cat {p}\n{vault.read(p)}" for p in inbox_rules]
    if other_rules:
        parts.append("other rules files (read the one for a folder before working in it):\n"
                     + "\n".join(other_rules))
    parts.append(f"context\n{json.dumps(context)}")
    facts = render_sender_facts(messages)
    if facts:
        parts.append(facts)
    return "\n\n".join(parts), [p for p in [root, *inbox_rules] if p]
