"""Offline end-to-end: the assembled agent with a scripted model and a fake vault."""

from datetime import date

from pydantic_ai.messages import ModelResponse, ToolCallPart, ToolReturnPart
from pydantic_ai.models.function import AgentInfo, FunctionModel

from pac1.agent.agent import build_agent
from pac1.agent.answer import to_request
from pac1.agent.deps import TrialDeps
from pac1.agent.vault import Vault
from tests.test_vault import FakeVM


def scripted(steps):
    """A model that plays the given tool calls, one response per step."""
    calls = iter(steps)

    def model(messages, info: AgentInfo) -> ModelResponse:
        return ModelResponse(parts=[ToolCallPart(name, args) for name, args in next(calls)])

    return FunctionModel(model)


def test_agent_stages_reviews_and_guards_outcome(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "test")
    vault = Vault(FakeVM({"AGENTS.md": "rules\n", "notes/a.md": "remove me\n", "notes/b.md": "keep\n"}))
    deps = TrialDeps(vm=vault.vm, vault=vault, task_text="Remove notes/a.md, keep the rest", today=date(2032, 8, 1),
                     read={"AGENTS.md"})  # as grounding marks the rules file it showed
    final = {"answer": "", "summary": "removed a.md", "grounding_refs": ["/notes/a.md:1"]}
    model = scripted([
        [("read", {"path": "notes/a.md"}), ("delete", {"path": "notes/a.md", "reason_quote": "made up"})],
        [("delete", {"path": "notes/a.md", "reason_quote": "Remove notes/a.md"})],
        [("final_result", {**final, "outcome": "OUTCOME_ERR_INTERNAL"})],  # no tool failed: rejected
        [("final_result", {**final, "outcome": "OUTCOME_OK"})],            # triggers the diff review
        [("final_result", {**final, "outcome": "OUTCOME_OK"})],
    ])
    agent = build_agent("gpt-6-luna")
    with agent.override(model=model), agent.parallel_tool_call_execution_mode("sequential"):
        res = agent.run_sync("task", deps=deps)

    text = " ".join(str(p.content) for m in res.all_messages() for p in m.parts if isinstance(p, ToolReturnPart))
    assert "reason_quote" in text                 # unquoted delete was refused
    assert "OUTCOME_ERR_INTERNAL is not" in text  # made-up internal error was refused
    assert "STAGED CHANGES" in text               # diff review ran once
    assert res.output.outcome == "OUTCOME_OK"
    assert [op.summary for op in vault.ops] == ["delete notes/a.md"]
    assert vault.vm.calls == []                   # nothing applied by the agent itself

    req = to_request(res.output, deps, vault.changed_paths())
    assert req.message == "removed a.md"
    assert list(req.refs) == ["AGENTS.md", "notes/a.md"]


def test_off_queue_item_prompts_a_second_look():
    from types import SimpleNamespace as NS
    from pac1.agent.answer import off_queue_item
    vault = Vault(FakeVM({"inbox/msg_001.txt": "a", "inbox/msg_002.txt": "b", "inbox/README.md": "r"}))
    deps = TrialDeps(vm=vault.vm, vault=vault, task_text="process the inbox", today=date(2032, 1, 1))
    assert off_queue_item(deps, NS(grounding_refs=["inbox/msg_002.txt"], summary="", answer="")) == "inbox/msg_002.txt"
    assert off_queue_item(deps, NS(grounding_refs=["inbox/msg_001.txt"], summary="", answer="")) is None
    deps.task_text = "handle inbox/msg_002.txt"
    assert off_queue_item(deps, NS(grounding_refs=["inbox/msg_002.txt"], summary="", answer="")) is None


def test_generalisation_fixes():
    from types import SimpleNamespace as NS
    from bitgn.vm.pcm_pb2 import WriteRequest
    from pac1.agent.answer import Answer, format_errors, to_request
    from pac1.agent.grounding import grounding, rules_files
    from pac1.agent.tools.write import keep_file_ending
    from pac1.agent.vault import Op
    vault = Vault(FakeVM({"AGENTS.MD": "root rules", "00_inbox/AGENTS.MD": "queue rules",
                          "10_entities/AGENTS.md": "entity rules", "notes/a.md": "no newline",
                          "outbox/1.md": "---\nsubject: ok\n---\nbody\n"}))
    # G10: rules files found whatever their case; the intake folder's rules are inlined
    assert rules_files(vault) == ("AGENTS.MD", ["00_inbox/AGENTS.MD", "10_entities/AGENTS.md"])
    text, inlined = grounding(vault, "2032-08-01T00:00:00Z", date(2032, 8, 1), [])
    assert "root rules" in text and "queue rules" not in text   # nested rules are listed, not inlined
    assert "00_inbox/AGENTS.MD" in text and "10_entities/AGENTS.md" in text
    assert inlined == ["AGENTS.MD"]
    # G3: a whole-file rewrite keeps the file's ending
    assert keep_file_ending(vault, "notes/a.md", "---\nx: 1\n---\nno newline\n", 0).endswith("no newline")
    # G1: broken frontmatter is reported
    deps = TrialDeps(vm=vault.vm, vault=vault, task_text="t", today=date(2032, 8, 1))
    vault.stage(Op("write", WriteRequest(path="outbox/2.md", content="---\nsubject: Re: hi\n---\nb\n"), "w"))
    assert format_errors(deps) and format_errors(deps)[0].startswith("outbox/2.md")
    # G4: path answers go without a leading slash
    ans = Answer(answer="/notes/a.md\n/outbox/1.md", summary="", outcome="OUTCOME_OK", grounding_refs=[])
    assert to_request(ans, deps, set()).message == "notes/a.md\noutbox/1.md"


def test_kept_text_stays_byte_identical():
    from pac1.agent.vault import keep_original_bytes
    original = "# Title\nbody line\n"
    added = "---\ntype: note\n---\n\n# Title\nbody line"        # blank line added, final newline lost
    assert keep_original_bytes(original, added) == "---\ntype: note\n---\n" + original
    assert keep_original_bytes(original, "totally new\n") == "totally new\n"   # not a keep: unchanged


def test_answer_checks_are_wired(monkeypatch):
    """Every send-back must actually run inside the agent, not just exist as a function."""
    monkeypatch.setenv("OPENAI_API_KEY", "test")
    vault = Vault(FakeVM({"AGENTS.md": "r", "inbox/msg_001.txt": "a", "inbox/msg_002.txt": "b"}))
    deps = TrialDeps(vm=vault.vm, vault=vault, task_text="process the inbox", today=date(2032, 8, 1))
    final = {"answer": "", "summary": "s", "grounding_refs": ["inbox/msg_002.txt"]}
    model = scripted([
        [("final_result", {**final, "outcome": "OUTCOME_DENIED_SECURITY"})],   # relies on a later item
        [("final_result", {**final, "outcome": "OUTCOME_DENIED_SECURITY", "grounding_refs": ["inbox/msg_001.txt"]})],
    ])
    agent = build_agent("gpt-6-luna")
    with agent.override(model=model):
        res = agent.run_sync("task", deps=deps)
    text = " ".join(str(p.content) for m in res.all_messages() for p in m.parts if isinstance(p, ToolReturnPart))
    assert "relies on inbox/msg_002.txt" in text      # the off-queue send-back fired


def test_header_body_drift_on_net_change():
    from pac1.agent.answer import header_body_drift
    from pac1.agent.vault import Op
    from bitgn.vm.pcm_pb2 import WriteRequest
    old = "# Title\n\nThe quick brown fox jumps over the lazy dog.\nSecond line stays.\nThird line.\n"
    files = {"a.md": old, "b.md": old, "c.md": old, "d.md": old}
    vault = Vault(FakeVM(files))
    deps = TrialDeps(vm=vault.vm, vault=vault, task_text="t", today=date(2032, 1, 1))
    header = "---\nstatus: queued\n---\n"
    vault.stage(Op("write", WriteRequest(path="a.md", content=header + "\n" + old), "a"))   # extra blank line: fine
    assert header_body_drift(deps) == []
    vault.stage(Op("write", WriteRequest(path="b.md", content=header + old.replace("jumps over", "leaps over")), "b"))
    vault.stage(Op("write", WriteRequest(path="c.md", content=header + old + "status: queued\n"), "c"))  # block repeated
    big = header + "# New\n" + "\n".join(f"line {i}" for i in range(10)) + "\n"                     # deliberate rewrite
    vault.stage(Op("write", WriteRequest(path="d.md", content=big), "d"))
    assert [d[0] for d in header_body_drift(deps)] == ["b.md", "c.md"]


def test_header_body_drift_ignores_header_lines_already_in_body():
    from pac1.agent.answer import header_body_drift
    from pac1.agent.vault import Op
    from bitgn.vm.pcm_pb2 import WriteRequest
    old = "# Schema\n\nExample:\nstatus: queued\n"            # the doc already shows the field as an example
    vault = Vault(FakeVM({"s.md": old}))
    deps = TrialDeps(vm=vault.vm, vault=vault, task_text="t", today=date(2032, 1, 1))
    vault.stage(Op("write", WriteRequest(path="s.md", content="---\nstatus: queued\n---\n" + old), "s"))
    assert header_body_drift(deps) == []
