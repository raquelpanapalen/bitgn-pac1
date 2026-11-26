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


def grounding(vault: Vault, runtime_time: str, today: date, messages: list[MessageFacts]) -> str:
    agents_md = vault.read("AGENTS.md") if vault.exists("AGENTS.md") else "(no AGENTS.md)"
    context = {"time": runtime_time, "today": today.isoformat(), "weekday": today.strftime("%A")}
    parts = [
        f"tree -L 2 /\n{render_tree(vault, '', 2)}",
        f"cat AGENTS.md\n{agents_md}",
        f"context\n{json.dumps(context)}",
    ]
    facts = render_sender_facts(messages)
    if facts:
        parts.append(facts)
    return "\n\n".join(parts)
