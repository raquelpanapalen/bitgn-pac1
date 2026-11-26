"""The final answer: what the model reports, what code checks, what BitGN receives."""

import re
from typing import Literal

from bitgn.vm.pcm_pb2 import AnswerRequest, Outcome as OutcomeCode
from pydantic import BaseModel, Field
from pydantic_ai import Agent, ModelRetry, RunContext
from pydantic_ai.messages import ModelResponse

from pac1.agent.deps import TrialDeps, norm
from pac1.agent.settings import CHECK_MODEL, MAX_ERR_INTERNAL_REJECTS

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


class NotFound(BaseModel):
    says_not_found: bool = Field(
        description="True if the final answer says that what the task asked for does not exist or was not found.")
    gives_substitute: bool = Field(
        description="True if, instead of exactly what the task asked for, the final answer offers a closest, "
                    "nearest, approximate or alternative match.")


_not_found_checker: Agent | None = None


async def says_not_found(task_text: str, out: "Answer") -> tuple[bool, float]:
    """A fast yes/no check (Decisions API): does the answer report that nothing exact was found?"""
    global _not_found_checker
    if _not_found_checker is None:
        _not_found_checker = Agent(CHECK_MODEL, output_type=NotFound,
                                   instructions="Read the task and the final answer an assistant gave.")
    res = await _not_found_checker.run(f"TASK: {task_text}\nFINAL ANSWER: {out.answer or out.summary}")
    response = next(m for m in reversed(res.all_messages()) if isinstance(m, ModelResponse))
    details = response.provider_details or {}
    conf = details.get("confidence", {})
    hits = [(f, float(conf.get(f, 1.0))) for f in ("says_not_found", "gives_substitute") if getattr(res.output, f)]
    return (True, max(c for _, c in hits)) if hits else (False, 0.0)


def _wants_alphabetical(task_text: str) -> bool:
    return bool(re.search(r"alphabetic|a\s*-\s*z\b|a to z", task_text, re.I))


def add_answer_checks(agent: Agent) -> None:
    @agent.output_validator
    async def check_answer(ctx: RunContext[TrialDeps], out: Answer) -> Answer:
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
        lines = [x for x in out.answer.strip().splitlines() if x.strip()]
        if (out.outcome == "OUTCOME_OK" and not deps.sort_checked and len(lines) > 1
                and _wants_alphabetical(deps.task_text) and lines != sorted(lines, key=str.casefold)):
            deps.sort_checked = True
            deps.checks.append("sort")
            raise ModelRetry("The task asks for alphabetical order, but the answer lines are not sorted. "
                             "Sort them and give your final answer again.")
        if out.outcome == "OUTCOME_OK" and CHECK_MODEL and not deps.not_found_checked:
            deps.not_found_checked = True
            try:
                found_nothing, confidence = await says_not_found(deps.task_text, out)
            except Exception as exc:  # a failed check never breaks the trial
                found_nothing, confidence = False, 0.0
                deps.checks.append({"not_found_error": repr(exc)[:200]})
            deps.checks.append({"not_found": found_nothing, "confidence": confidence})
            if found_nothing and confidence >= 0.8:
                raise ModelRetry("Your answer does not give exactly what the task asks for: it says it was "
                                 "not found, or offers a closest or alternative match. If exactly what was "
                                 "asked for does not exist, the outcome is OUTCOME_NONE_CLARIFICATION (never a "
                                 "substitute with OUTCOME_OK). Search again if unsure, then give your final "
                                 "answer again.")
        return out


def to_request(ans: Answer, deps: TrialDeps, changed: set[str]) -> AnswerRequest:
    """Message = the exact value if one was asked, else the summary; refs built by code."""
    refs = sorted({norm(r) for r in ans.grounding_refs} | deps.read | changed | deps.hits)
    message = ans.answer.strip() or ans.summary.strip()
    return AnswerRequest(message=message, outcome=OutcomeCode.Value(ans.outcome), refs=refs)
