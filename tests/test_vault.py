from types import SimpleNamespace as NS

import pytest

from bitgn.vm.pcm_pb2 import DeleteRequest, WriteRequest
from pac1.agent.vault import Op, Vault, VaultError


class FakeVM:
    def __init__(self, files: dict[str, str]):
        self.files = files
        self.calls = []

    def tree(self, req):
        root = {"children": {}}
        for path in self.files:
            node = root
            for part in path.split("/")[:-1]:
                node = node["children"].setdefault(part, {"children": {}})
            node["children"][path.split("/")[-1]] = None

        def build(name, node):
            if node is None:
                return NS(name=name, is_dir=False, children=[])
            return NS(name=name, is_dir=True, children=[build(k, v) for k, v in node["children"].items()])

        return NS(root=build("/", root))

    def read(self, req):
        return NS(path=req.path, content=self.files[req.path])

    def write(self, req):
        self.calls.append(("write", req.path))
        self.last_write = req

    def delete(self, req):
        self.calls.append(("delete", req.path))


@pytest.fixture
def vault():
    return Vault(FakeVM({
        "AGENTS.md": "rules\n",
        "contacts/cont_001.json": '{"name": "Sven Busch"}\n',
        "docs/channels/Telegram.txt": "".join(f"user{i} blacklisted\n" for i in range(25)) + "user99 ok\n",
    }))


def test_search_is_uncapped_and_counts_exactly(vault):
    hits = vault.search("blacklisted")
    assert len(hits) == 25
    assert hits[0] == ("docs/channels/Telegram.txt", 1, "user0 blacklisted")


def test_find_matches_substring_case_insensitively(vault):
    assert vault.find("BUSCH") == []          # names are not file contents
    assert vault.find("cont_0") == ["contacts/cont_001.json"]
    assert vault.find("*.json") == ["contacts/cont_001.json"]


def test_list_and_missing(vault):
    assert vault.list("") == ["AGENTS.md", "contacts/", "docs/"]
    with pytest.raises(VaultError):
        vault.read("nope.md")


def test_staged_changes_apply_only_on_request(vault):
    vault.stage(Op("write", WriteRequest(path="outbox/1.json", content="{}"), "write outbox/1.json"))
    vault.stage(Op("delete", DeleteRequest(path="AGENTS.md"), "delete AGENTS.md"))
    assert vault.read("outbox/1.json") == "{}"
    assert not vault.exists("AGENTS.md")
    assert vault.vm.calls == []                # nothing touched the real vault yet
    vault.unstage(2)                           # drop the delete (change #2)
    assert vault.exists("AGENTS.md")
    assert vault.apply() == []
    assert vault.vm.calls == [("write", "outbox/1.json")]


def test_ranged_write(vault):
    vault.stage(Op("write", WriteRequest(path="docs/channels/Telegram.txt", content="X", start_line=2, end_line=3), "edit"))
    lines = vault.read("docs/channels/Telegram.txt").splitlines()
    assert lines[:3] == ["user0 blacklisted", "X", "user3 blacklisted"]
    assert "-user1 blacklisted" in vault.diff()


def test_reset_drops_all_staged_changes(vault):
    vault.stage(Op("delete", DeleteRequest(path="AGENTS.md"), "delete AGENTS.md"))
    vault.reset()
    assert vault.ops == [] and vault.exists("AGENTS.md")


def test_net_ops_write_each_file_once(vault):
    vault.stage(Op("write", WriteRequest(path="outbox/1.json", content="{}"), "w1"))
    vault.stage(Op("write", WriteRequest(path="outbox/1.json", content='{"a": 1}'), "w2"))
    vault.stage(Op("write", WriteRequest(path="tmp.md", content="x"), "w3"))
    vault.stage(Op("delete", DeleteRequest(path="tmp.md"), "d"))       # created then deleted: nothing
    vault.stage(Op("delete", DeleteRequest(path="AGENTS.md"), "d2"))   # existed before: deleted
    assert vault.apply() == []
    assert vault.vm.calls == [("write", "outbox/1.json"), ("delete", "AGENTS.md")]


def test_unstage_numbers_stay_stable(vault):
    for i in range(3):
        vault.stage(Op("write", WriteRequest(path=f"n{i}.md", content="x"), f"w{i}"))
    vault.unstage(1)
    vault.unstage(2)                           # still #2, not renumbered to #1
    assert [op.num for op in vault.ops] == [3]
    assert vault.diff().startswith("#3 w2")
    with pytest.raises(VaultError):
        vault.unstage(1)
