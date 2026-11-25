"""Execute schema commands against the PCM runtime."""

from collections.abc import Callable

from bitgn.vm.pcm_connect import PcmRuntimeClientSync
from bitgn.vm.pcm_pb2 import (
    AnswerRequest,
    ContextRequest,
    DeleteRequest,
    FindRequest,
    ListRequest,
    MkDirRequest,
    MoveRequest,
    Outcome,
    ReadRequest,
    SearchRequest,
    TreeRequest,
    WriteRequest,
)
from pydantic import BaseModel

from pac1.agent.schema import (
    ReportTaskCompletion,
    Req_Context,
    Req_Delete,
    Req_Find,
    Req_List,
    Req_MkDir,
    Req_Move,
    Req_Read,
    Req_Search,
    Req_Tree,
    Req_Write,
)

OUTCOME_BY_NAME = {
    "OUTCOME_OK": Outcome.OUTCOME_OK,
    "OUTCOME_DENIED_SECURITY": Outcome.OUTCOME_DENIED_SECURITY,
    "OUTCOME_NONE_CLARIFICATION": Outcome.OUTCOME_NONE_CLARIFICATION,
    "OUTCOME_NONE_UNSUPPORTED": Outcome.OUTCOME_NONE_UNSUPPORTED,
    "OUTCOME_ERR_INTERNAL": Outcome.OUTCOME_ERR_INTERNAL,
}

FIND_KIND = {"all": 0, "files": 1, "dirs": 2}

Handler = Callable[[PcmRuntimeClientSync, BaseModel], object]

HANDLERS: dict[type[BaseModel], Handler] = {
    Req_Context: lambda vm, c: vm.context(ContextRequest()),
    Req_Tree: lambda vm, c: vm.tree(TreeRequest(root=c.root, level=c.level)),
    Req_Find: lambda vm, c: vm.find(
        FindRequest(root=c.root, name=c.name, type=FIND_KIND[c.kind], limit=c.limit)
    ),
    Req_Search: lambda vm, c: vm.search(SearchRequest(root=c.root, pattern=c.pattern, limit=c.limit)),
    Req_List: lambda vm, c: vm.list(ListRequest(name=c.path)),
    Req_Read: lambda vm, c: vm.read(
        ReadRequest(path=c.path, number=c.number, start_line=c.start_line, end_line=c.end_line)
    ),
    Req_Write: lambda vm, c: vm.write(
        WriteRequest(path=c.path, content=c.content, start_line=c.start_line, end_line=c.end_line)
    ),
    Req_Delete: lambda vm, c: vm.delete(DeleteRequest(path=c.path)),
    Req_MkDir: lambda vm, c: vm.mk_dir(MkDirRequest(path=c.path)),
    Req_Move: lambda vm, c: vm.move(MoveRequest(from_name=c.from_name, to_name=c.to_name)),
    # PAC1 grading consumes the recorded outcome, so the agent must pick one explicitly.
    ReportTaskCompletion: lambda vm, c: vm.answer(
        AnswerRequest(message=c.message, outcome=OUTCOME_BY_NAME[c.outcome], refs=c.grounding_refs)
    ),
}


def dispatch(vm: PcmRuntimeClientSync, cmd: BaseModel):
    handler = HANDLERS.get(type(cmd))
    if handler is None:
        raise ValueError(f"Unknown command: {cmd}")
    return handler(vm, cmd)
