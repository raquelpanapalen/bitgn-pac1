"""In-memory copy of the trial's vault: exact search, counting and staged changes.

Reads come from the copy; changes are staged on it and only replayed to the real
vault by `apply()`, after the final answer is accepted. The copy is rebuilt from
the loaded snapshot plus the staged operations, so dropping one is exact.
"""

import difflib
import fnmatch
import re
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass

from bitgn.vm.pcm_connect import PcmRuntimeClientSync
from bitgn.vm.pcm_pb2 import ReadRequest, TreeRequest, WriteRequest
from google.protobuf.message import Message

MAX_PRELOAD_FILES = 500


def clean(path: str) -> str:
    return path.strip().strip("/")


def keep_original_bytes(original: str | None, content: str) -> str:
    """When a write adds text in front of a file's original content and keeps the rest, keep the kept
    part byte for byte: rebuild it as the added text + one newline + the original bytes. The model
    tends to add a blank line or change the file ending; a write that keeps a body never intends that.
    """
    if not original or not original.strip():
        return content
    core = original.rstrip("\n")
    body = content.rstrip("\n")
    if body == core or not body.endswith(core):
        return content
    added = body[: len(body) - len(core)].rstrip("\n")
    if not added.strip():
        return content
    return added + "\n" + original


class VaultError(Exception):
    """A tool request the vault can't satisfy (missing file, bad pattern...)."""


# staged operation kind -> runtime client method that applies it
APPLY = {"write": "write", "delete": "delete", "mkdir": "mk_dir", "move": "move"}


@dataclass
class Op:
    kind: str            # write | delete | mkdir | move
    request: Message     # the runtime request to replay (WriteRequest, DeleteRequest, ...)
    summary: str
    num: int = 0         # stable change number shown to the model; never reused in a trial


class Vault:
    def __init__(self, vm: PcmRuntimeClientSync):
        self.vm = vm
        self.base: dict[str, str] = {}
        self.base_dirs: set[str] = set()
        self.complete = True
        self.ops: list[Op] = []
        self._next_num = 1
        self._load()
        self._rebuild()

    # --- loading ------------------------------------------------------------------

    def _load(self) -> None:
        root = self.vm.tree(TreeRequest(root="", level=0)).root
        paths: list[str] = []

        def walk(entry, prefix: str) -> None:
            for child in entry.children:
                p = f"{prefix}/{child.name}".strip("/")
                if child.is_dir:
                    self.base_dirs.add(p)
                    walk(child, p)
                else:
                    paths.append(p)

        walk(root, "")
        self.complete = len(paths) <= MAX_PRELOAD_FILES
        self._all_paths = set(paths)
        if self.complete:
            with ThreadPoolExecutor(max_workers=8) as pool:
                for p, content in zip(paths, pool.map(self._fetch, paths)):
                    self.base[p] = content

    def _fetch(self, path: str) -> str:
        return self.vm.read(ReadRequest(path=path)).content

    def _rebuild(self) -> None:
        self.files = dict(self.base)
        self.dirs = set(self.base_dirs)
        self.paths = set(self._all_paths)
        for op in self.ops:
            self._apply_local(op)

    # --- reading ------------------------------------------------------------------

    def existed_or_exists(self, path: str) -> bool:
        p = clean(path)
        return p in self.paths or p in self._all_paths or p in self.dirs

    def exists(self, path: str) -> bool:
        p = clean(path)
        return p in self.paths or p in self.dirs

    def read(self, path: str) -> str:
        p = clean(path)
        if p not in self.paths:
            raise VaultError(f"file not found: {path}")
        if p not in self.files:  # lazy mode
            self.base[p] = self._fetch(p)
            self.files[p] = self.base[p]
        return self.files[p]

    def list(self, path: str) -> list[str]:
        p = clean(path)
        if p and p not in self.dirs:
            raise VaultError(f"folder not found: {path}")
        prefix = f"{p}/" if p else ""
        names = set()
        for item in self.paths | self.dirs:
            if item.startswith(prefix) and item != p:
                head = item[len(prefix):].split("/", 1)[0]
                full = prefix + head
                names.add(head + "/" if full in self.dirs else head)
        return sorted(names)

    def under(self, root: str) -> list[str]:
        r = clean(root)
        return sorted(p for p in self.paths if not r or p == r or p.startswith(r + "/"))

    def find(self, pattern: str, root: str = "", kind: str = "all") -> list[str]:
        pat = pattern.strip().lower()
        pool = []
        if kind in ("all", "files"):
            pool += self.under(root)
        if kind in ("all", "dirs"):
            r = clean(root)
            pool += sorted(d for d in self.dirs if not r or d.startswith(r + "/"))
        glob = any(c in pat for c in "*?[")
        return [p for p in pool
                if (fnmatch.fnmatch(p.lower(), pat) or fnmatch.fnmatch(p.lower().rsplit("/", 1)[-1], pat))
                or (not glob and pat in p.lower())]

    def search(self, pattern: str, root: str = "", ignore_case: bool = False) -> list[tuple[str, int, str]]:
        try:
            rx = re.compile(pattern, re.IGNORECASE if ignore_case else 0)
        except re.error as exc:
            raise VaultError(f"bad regex: {exc}") from exc
        out = []
        for p in self.under(root):
            for i, line in enumerate(self.read(p).splitlines(), 1):
                if rx.search(line):
                    out.append((p, i, line))
        return out

    # --- staging ------------------------------------------------------------------

    def stage(self, op: Op) -> None:
        self._apply_local(op)
        op.num = self._next_num
        self._next_num += 1
        self.ops.append(op)

    def reset(self) -> None:
        """Drop every staged change."""
        self.ops.clear()
        self._rebuild()

    def unstage(self, number: int) -> Op:
        """Drop the staged change with this number. Numbers stay stable after a drop."""
        for i, op in enumerate(self.ops):
            if op.num == number:
                self.ops.pop(i)
                self._rebuild()
                return op
        raise VaultError(f"no staged change #{number} (still staged: {[op.num for op in self.ops] or 'none'})")

    def _apply_local(self, op: Op) -> None:
        r = op.request
        if op.kind == "write":
            p = clean(r.path)
            old = self.files.get(p, "") if p in self.paths else ""
            if r.start_line > 0:
                lines = old.splitlines(keepends=True)
                end = r.end_line if r.end_line > 0 else len(lines)
                new = r.content if r.content.endswith("\n") or not r.content else r.content + "\n"
                lines[r.start_line - 1:end] = [new]
                content = "".join(lines)
            else:
                content = r.content
            content = keep_original_bytes(self.base.get(p), content)
            self.files[p] = content
            self.paths.add(p)
            self._add_parents(p)
        elif op.kind == "delete":
            p = clean(r.path)
            self.paths.discard(p)
            self.files.pop(p, None)
        elif op.kind == "mkdir":
            p = clean(r.path)
            self.dirs.add(p)
            self._add_parents(p)
        elif op.kind == "move":
            a, b = clean(r.from_name), clean(r.to_name)
            if a in self.paths:
                self.files[b] = self.files.pop(a, self.base.get(a, ""))
                self.paths.discard(a)
                self.paths.add(b)
                self._add_parents(b)

    def _add_parents(self, p: str) -> None:
        parts = p.split("/")[:-1]
        for i in range(1, len(parts) + 1):
            self.dirs.add("/".join(parts[:i]))

    def diff(self) -> str:
        """Staged changes for review. A file written several times is shown once, with every staged
        number and the net change, so a later fix isn't mistaken for a duplicate."""
        if not self.ops:
            return "(no staged changes)"
        out, shown = [], set()
        for op in self.ops:
            if op.kind != "write":
                out.append(f"#{op.num} {op.summary}")
                continue
            p = clean(op.request.path)
            if p in shown:
                continue
            shown.add(p)
            nums = [o.num for o in self.ops if o.kind == "write" and clean(o.request.path) == p]
            label = " ".join(f"#{n}" for n in nums)
            note = f" ({len(nums)} staged writes; the vault gets only their combined result below)" if len(nums) > 1 else ""
            out.append(f"{label} {op.summary if len(nums) == 1 else 'write ' + p}{note}")
            d = list(difflib.unified_diff(self.base.get(p, "").splitlines(), self.files.get(p, "").splitlines(),
                                          lineterm="", n=1))[2:]
            out.extend("    " + line for line in d[:40])
            if len(d) > 40:
                out.append(f"    ... {len(d) - 40} more diff lines")
        return "\n".join(out)

    def net_ops(self) -> list[Op]:
        """The staged changes reduced to their net effect, so each file is written at most once.

        Every written file gets one whole-file write with its final content from the copy, so the
        real file equals what the agent saw; a file created and then deleted gets nothing. Moves keep
        exact replay order.
        """
        if any(op.kind == "move" for op in self.ops):
            return list(self.ops)
        writes: dict[str, list[Op]] = {}
        for op in self.ops:
            if op.kind == "write":
                writes.setdefault(clean(op.request.path), []).append(op)
        out = [op for op in self.ops if op.kind == "mkdir"]
        for p, ops in writes.items():
            if p not in self.paths:
                continue  # written, then deleted
            # always the full final content from the copy, so the real file equals what the agent saw
            req = WriteRequest(path=ops[-1].request.path, content=self.files[p])
            out.append(Op("write", req, ops[0].summary if len(ops) == 1 else f"write {p} (net of {len(ops)} writes)"))
        for op in self.ops:
            if op.kind == "delete" and clean(op.request.path) in self._all_paths:
                out.append(op)  # deleting a file that existed before the trial
        return out

    def apply(self) -> list[str]:
        """Apply the net staged changes to the real vault. Returns errors."""
        errors = []
        for op in self.net_ops():
            try:
                getattr(self.vm, APPLY[op.kind])(op.request)
            except Exception as exc:  # keep going: report what failed
                errors.append(f"{op.summary}: {exc}")
        return errors

    def changed_paths(self) -> set[str]:
        out = set()
        for op in self.ops:
            r = op.request
            if op.kind == "move":
                out |= {clean(r.from_name), clean(r.to_name)}
            else:
                out.add(clean(r.path))
        return out
