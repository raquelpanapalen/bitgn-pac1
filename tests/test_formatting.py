from types import SimpleNamespace as NS

from pac1.agent.formatting import format_result
from pac1.agent.schema import Req_List, Req_Read, Req_Search, Req_Tree


def test_tree():
    result = NS(root=NS(name="/", children=[NS(name="a", children=[NS(name="b", children=[])]), NS(name="c", children=[])]))
    out = format_result(Req_Tree(tool="tree", level=2, root="/"), result)
    assert out == "tree -L 2 /\n/\n├── a\n│   └── b\n└── c"


def test_list_marks_dirs_and_empty():
    cmd = Req_List(tool="list", path="/x")
    assert format_result(cmd, NS(entries=[NS(name="d", is_dir=True), NS(name="f", is_dir=False)])) == "ls /x\nd/\nf"
    assert format_result(cmd, NS(entries=[])) == "ls /x\n."


def test_read_variants():
    res = NS(content="hello")
    assert format_result(Req_Read(tool="read", path="a.md"), res) == "cat a.md\nhello"
    assert format_result(Req_Read(tool="read", path="a.md", number=True), res) == "cat -n a.md\nhello"
    assert format_result(Req_Read(tool="read", path="a.md", start_line=3), res) == "sed -n '3,$p' a.md\nhello"


def test_search_quotes_pattern():
    res = NS(matches=[NS(path="/a.md", line=2, line_text="foo bar")])
    out = format_result(Req_Search(tool="search", pattern="foo bar"), res)
    assert out == "rg -n --no-heading -e 'foo bar' /\n/a.md:2:foo bar"


def test_none_result():
    assert format_result(Req_List(tool="list"), None) == "{}"
