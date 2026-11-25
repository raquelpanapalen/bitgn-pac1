"""Thin model-provider wrapper. Swap the implementation to change providers."""

from openai import OpenAI

from pac1.agent.schema import NextStep


class LLM:
    def __init__(self, model: str):
        self.model = model
        self._client = OpenAI()

    def next_step(self, messages: list[dict]) -> NextStep:
        resp = self._client.beta.chat.completions.parse(
            model=self.model,
            response_format=NextStep,
            messages=messages,
            max_completion_tokens=16384,
        )
        return resp.choices[0].message.parsed
