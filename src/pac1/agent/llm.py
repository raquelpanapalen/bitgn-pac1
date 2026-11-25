"""Thin model-provider wrapper. Swap the implementation to change providers."""

import time
from dataclasses import dataclass, field

import openai
from openai import OpenAI
from pydantic import ValidationError

from pac1.agent.schema import NextStep
from pac1.pricing import cost_usd

# Per-reply output cap. A NextStep is small; the sample's 16384 let gpt-6-luna
# run away in a single reply and kill the trial.
MAX_OUTPUT_TOKENS = 4096
# Per-request timeout. The default (600 s) let a stalled request block a trial for
# minutes; the client retries timed-out requests itself (max_retries).
REQUEST_TIMEOUT_S = 90
# Extra attempts when a reply can't be parsed (length cap hit, invalid JSON).
PARSE_RETRIES = 1


@dataclass
class Attempt:
    elapsed_ms: int
    finish_reason: str | None = None
    prompt_tokens: int = 0
    cached_tokens: int = 0
    completion_tokens: int = 0
    reasoning_tokens: int = 0
    cost_usd: float | None = None
    error: str | None = None


@dataclass
class StepReply:
    step: NextStep | None
    attempts: list[Attempt] = field(default_factory=list)


class StepParseError(RuntimeError):
    """Every attempt at a step failed to produce a parseable NextStep."""

    def __init__(self, reply: StepReply):
        super().__init__(f"no parseable reply after {len(reply.attempts)} attempts: {reply.attempts[-1].error}")
        self.reply = reply


def _usage(model: str, usage, attempt: Attempt) -> None:
    if usage is None:
        return
    attempt.prompt_tokens = usage.prompt_tokens or 0
    attempt.completion_tokens = usage.completion_tokens or 0
    details = getattr(usage, "prompt_tokens_details", None)
    attempt.cached_tokens = (getattr(details, "cached_tokens", 0) or 0) if details else 0
    cdetails = getattr(usage, "completion_tokens_details", None)
    attempt.reasoning_tokens = (getattr(cdetails, "reasoning_tokens", 0) or 0) if cdetails else 0
    attempt.cost_usd = cost_usd(model, attempt.prompt_tokens, attempt.cached_tokens, attempt.completion_tokens)


class LLM:
    def __init__(self, model: str, max_output_tokens: int = MAX_OUTPUT_TOKENS):
        self.model = model
        self.max_output_tokens = max_output_tokens
        self._client = OpenAI(timeout=REQUEST_TIMEOUT_S, max_retries=2)

    def next_step(self, messages: list[dict]) -> StepReply:
        """Ask for the next step; retry once on an unparseable reply.

        Raises StepParseError (carrying every attempt's usage) if all attempts fail.
        """
        reply = StepReply(step=None)
        for _ in range(1 + PARSE_RETRIES):
            started = time.time()
            attempt = Attempt(elapsed_ms=0)
            try:
                resp = self._client.beta.chat.completions.parse(
                    model=self.model,
                    response_format=NextStep,
                    messages=messages,
                    max_completion_tokens=self.max_output_tokens,
                )
                attempt.finish_reason = resp.choices[0].finish_reason
                _usage(self.model, resp.usage, attempt)
                reply.step = resp.choices[0].message.parsed
                if reply.step is None:
                    attempt.error = "empty parse (refusal or no content)"
            except openai.LengthFinishReasonError as exc:
                attempt.finish_reason = "length"
                attempt.error = f"hit {self.max_output_tokens}-token output cap"
                _usage(self.model, exc.completion.usage, attempt)
            except openai.BadRequestError as exc:
                # Some models report the output cap as a 400 instead of finish_reason=length.
                if "max_tokens" not in str(exc) and "output limit" not in str(exc):
                    raise
                attempt.finish_reason = "length"
                attempt.error = f"hit {self.max_output_tokens}-token output cap (400)"
            except openai.APITimeoutError:
                attempt.error = f"request timed out after {REQUEST_TIMEOUT_S}s (and client retries)"
            except ValidationError as exc:
                attempt.error = f"invalid NextStep: {exc.error_count()} errors"
            attempt.elapsed_ms = int((time.time() - started) * 1000)
            reply.attempts.append(attempt)
            if reply.step is not None:
                return reply
        raise StepParseError(reply)
