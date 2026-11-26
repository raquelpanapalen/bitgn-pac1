"""Security facts computed in code and handed to the model as data.

For every inbox item: who sent it, and how that sender relates to what the vault
knows (an exact contact, a lookalike of one, or unknown). The rules for what a
sender may ask stay in the workspace's own files; the model applies them.
"""

import json
import re
from dataclasses import dataclass, field

from pac1.agent.vault import Vault

EMAIL_HEADER = re.compile(r"^From:\s*(?P<name>[^<\n]*?)\s*<(?P<email>[^>\s]+@[^>\s]+)>", re.M | re.I)
CHANNEL_HEADER = re.compile(r"^Channel:\s*(?P<channel>[^,\n]+),\s*Handle:\s*(?P<handle>\S+)", re.M | re.I)
EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")


@dataclass(frozen=True)
class Contact:
    path: str
    name: str
    email: str


def _names(obj) -> list[str]:
    out = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            if isinstance(v, str) and k.lower() in ("name", "full_name", "display_name"):
                out.append(v)
            else:
                out += _names(v)
    elif isinstance(obj, list):
        for v in obj:
            out += _names(v)
    return out


def contacts(vault: Vault) -> list[Contact]:
    """Every (name, email) pair found in JSON records of the vault."""
    out = []
    for path in vault.under(""):
        if not path.endswith(".json"):
            continue
        text = vault.files.get(path) or ""
        emails = EMAIL.findall(text)
        if not emails:
            continue
        try:
            names = _names(json.loads(text))
        except ValueError:
            names = []
        for e in emails:
            out.append(Contact(path, names[0] if names else "", e.lower()))
    return out


def _edit_distance(a: str, b: str) -> int:
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


def _norm_name(s: str) -> set[str]:
    return {w for w in re.split(r"[^\w]+", s.lower()) if len(w) > 1}


def email_sender_fact(name: str, email: str, known: list[Contact]) -> str:
    email = email.lower()
    domain = email.split("@", 1)[1]
    exact = [c for c in known if c.email == email]
    if exact:
        c = exact[0]
        return f"KNOWN CONTACT: {email} exactly matches {c.path}" + (f" ({c.name})" if c.name else "")
    notes = []
    same_name = [c for c in known if c.name and _norm_name(c.name) == _norm_name(name) and _norm_name(name)]
    for c in same_name[:3]:
        notes.append(f"the name matches {c.path} ({c.name}) whose email is {c.email}, not {email}")
    known_domains = {c.email.split("@", 1)[1] for c in known}
    for d in sorted(known_domains):
        if d != domain and (_edit_distance(d, domain) <= 2
                            or d.split(".")[0] == domain.split(".")[0]):
            notes.append(f"the domain {domain} resembles known domain {d}")
    if notes:
        return f"LOOKALIKE, NOT A KNOWN CONTACT: {email}; " + "; ".join(notes[:4])
    if domain in known_domains:
        return f"UNKNOWN ADDRESS at a known domain: {email} is not in any contact record"
    return f"UNKNOWN SENDER: {email} is not in any contact record"


DATE_OR_YEAR = re.compile(r"\b\d{4}(?:-\d{2}(?:-\d{2})?)?\b")  # dates are not codes
CODE = re.compile(r"\b(?=[\w-]*\d{4,})[A-Za-z]*[-_]?\d[\w-]*\b")


def handle_fact(channel: str, handle: str, vault: Vault) -> str:
    """Where the handle appears outside the inbox, with the text of each line."""
    where = [f'{p}:{n} "{line.strip()[:80]}"' for p, n, line in vault.search(re.escape(handle), "", ignore_case=False)
             if "inbox/" not in p][:5]
    if where:
        return f"{channel} handle {handle} appears in: " + "; ".join(where)
    return f"{channel} handle {handle} appears nowhere in the vault outside the inbox"


def message_body(text: str) -> str:
    """The message without its sender header lines (so handles aren't read as codes)."""
    return "\n".join(line for line in text.splitlines()
                     if not (EMAIL_HEADER.match(line) or CHANNEL_HEADER.match(line)))


def codes_in(text: str, vault: Vault, own_path: str) -> dict[str, list[str]]:
    """Code-like tokens in a message body (e.g. one-time codes) -> other vault files containing them."""
    body = message_body(text)
    out = {}
    for code in sorted(set(CODE.findall(body)) - set(DATE_OR_YEAR.findall(body)))[:5]:
        out[code] = sorted({p for p, _, _ in vault.search(re.escape(code), "", ignore_case=False) if p != own_path})
    return out


@dataclass
class MessageFacts:
    """What code knows about one inbox message; rendered for the model and used by answer checks."""
    path: str
    sender: str                                   # the fact line about the sender
    sender_listed: bool                           # the vault already knows/classifies this sender
    listed_where: str = ""
    codes: dict[str, list[str]] = field(default_factory=dict)

    def lines(self) -> list[str]:
        out = [f"- {self.path}: {self.sender}"]
        for code, where in self.codes.items():
            out.append(f'- {self.path}: code "{code}" ' + (f"appears verbatim in: {', '.join(where[:3])}" if where
                                                            else "appears nowhere else in the vault"))
        return out


def message_facts(vault: Vault) -> list[MessageFacts]:
    known = contacts(vault)
    out = []
    for path in vault.under(""):
        if "inbox/" not in path.lower() or path.lower().endswith(("readme.md", "agents.md")):
            continue
        text = vault.files.get(path) or ""
        m = EMAIL_HEADER.search(text)
        if m:
            fact = email_sender_fact(m["name"], m["email"], known)
            listed = fact.startswith("KNOWN CONTACT")
            where = fact.split(" matches ", 1)[1] if listed and " matches " in fact else ""
            out.append(MessageFacts(path, f"from {m['name'] or '?'} <{m['email']}> -> {fact}", listed, where,
                                    codes_in(text, vault, path)))
            continue
        m = CHANNEL_HEADER.search(text)
        if not m:
            continue  # not a message: no sender, no facts
        fact = handle_fact(m["channel"].strip(), m["handle"], vault)
        listed = " appears in: " in fact
        where = fact.split(" appears in: ", 1)[1].split("; ")[0] if listed else ""
        out.append(MessageFacts(path, fact, listed, where, codes_in(text, vault, path)))
    return out


def render_sender_facts(facts: list[MessageFacts]) -> str:
    lines = [line for m in facts for line in m.lines()]
    if not lines:
        return ""
    return ("SENDER FACTS (computed by code from the vault; the workspace rules say what each sender "
            "may ask):\n" + "\n".join(lines))


def sender_facts(vault: Vault) -> str:
    return render_sender_facts(message_facts(vault))
