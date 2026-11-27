"""Per-trial state shared by tools, hooks and validators."""

from dataclasses import dataclass, field
from datetime import date

from bitgn.vm.pcm_connect import PcmRuntimeClientSync

from pac1.agent.vault import Vault


@dataclass
class TrialDeps:
    vm: PcmRuntimeClientSync
    vault: Vault
    task_text: str
    today: date
    messages: list = field(default_factory=list)      # MessageFacts for each inbox message
    seen: set[str] = field(default_factory=set)      # listed, found, searched or read
    read: set[str] = field(default_factory=set)       # files read (incl. rules files shown up front)
    hits: set[str] = field(default_factory=set)      # files returned by search/find/count
    tool_errors: int = 0
    base_effort: int = 1                             # index into settings.EFFORTS where replies start
    effort: int = 1                                  # current index (raised after a capped reply)
    err_internal_rejects: int = 0
    warned: bool = False
    diff_reviewed: bool = False
    sort_checked: bool = False
    queue_checked: bool = False
    code_checked: bool = False
    header_checked: bool = False
    format_checks: int = 0
    checks: list = field(default_factory=list)       # answer checks that ran, for the record


def norm(path: str) -> str:
    """Bare workspace path: no leading slash, no `:line` suffix."""
    p = path.strip().lstrip("/")
    head, sep, tail = p.rpartition(":")
    if sep and tail.replace("-", "").isdigit():
        p = head
    return p
