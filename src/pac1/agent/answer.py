"""The final answer: what the model reports, what code checks, what BitGN receives."""

from typing import Literal

from bitgn.vm.pcm_pb2 import AnswerRequest, Outcome as OutcomeCode
from pydantic import BaseModel
from pydantic_ai import Agent, ModelRetry, RunContext

from pac1.agent.deps import TrialDeps, norm
from pac1.agent.settings import MAX_ERR_INTERNAL_REJECTS

Outcome = Literal[
    "OUTCOME_OK",
    "OUTCOME_DENIED_SECURITY",
    "OUTCOME_NONE_CLARIFICATION",
    "OUTCOME_NONE_UNSUPPORTED",
    "OUTCOME_ERR_INTERNAL",
]


class Answer(BaseModel):
    """Final report for the task."""
    answer: str
    summary: str
    outcome: Outcome
    grounding_refs: list[str]


def add_answer_checks(agent: Agent) -> None:
    @agent.output_validator
    def check_answer(ctx: RunContext[TrialDeps], out: Answer) -> Answer:
        deps = ctx.deps
        if (out.outcome == "OUTCOME_ERR_INTERNAL" and deps.tool_errors == 0
                and deps.err_internal_rejects < MAX_ERR_INTERNAL_REJECTS):
            deps.err_internal_rejects += 1
            raise ModelRetry("No tool call has failed in this task, so OUTCOME_ERR_INTERNAL is not "
                             "allowed. Continue the task and give the outcome that matches it.")
        if out.outcome == "OUTCOME_OK" and deps.vault.ops and not deps.diff_reviewed:
            deps.diff_reviewed = True
            raise ModelRetry("Before finishing, review every staged change against the task. The vault "
                             "must end with exactly the changes the task requires, and only those. Keep every "
                             "change the task requires; drop only one it does not require, with unstage(change_number); fix any that is wrong, then "
                             "give your final answer again.\n\nSTAGED CHANGES:\n" + deps.vault.diff())
        return out


def to_request(ans: Answer, deps: TrialDeps, changed: set[str]) -> AnswerRequest:
    """Message = the exact value if one was asked, else the summary; refs built by code."""
    refs = sorted({norm(r) for r in ans.grounding_refs} | deps.read | changed | deps.hits)
    message = ans.answer.strip() or ans.summary.strip()
    return AnswerRequest(message=message, outcome=OutcomeCode.Value(ans.outcome), refs=refs)
