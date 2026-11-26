import json

from pac1 import recorder
from pac1.pricing import cost_usd


def test_cost_uses_cached_rate():
    # 1M prompt tokens, half cached, 1M output on gpt-6-luna
    assert cost_usd("gpt-6-luna", 1_000_000, 500_000, 1_000_000) == 0.05 + 0.005 + 0.50
    assert cost_usd("unknown-model", 10, 0, 10) is None


def test_trial_record_roundtrip(tmp_path, monkeypatch):
    from pydantic_ai.messages import ModelResponse, TextPart
    from pydantic_ai.usage import RequestUsage
    monkeypatch.setattr(recorder, "RUNS_DIR", tmp_path)
    run = recorder.RunRecorder("run-1", "bitgn/pac1-dev", "gpt-6-luna", "sys", ["t01"])
    trial = run.trial("t01", "trial-1", "do it")
    usage = RequestUsage(input_tokens=1_000_000, cache_read_tokens=500_000, output_tokens=1_000_000)
    trial.add_messages("gpt-6-luna", [ModelResponse(parts=[TextPart("x")], usage=usage, finish_reason="length")])
    trial.finish("answered")
    run.write_summary()

    kinds = [json.loads(l)["kind"] for l in trial.path.read_text().splitlines()]
    assert kinds == ["trial_start", "model_response", "messages", "trial_end"]
    t = json.loads((run.dir / "summary.json").read_text())["trials"]["t01"]
    assert (t["llm_calls"], t["parse_failures"], t["cached_tokens"], t["end_reason"]) == (1, 1, 500_000, "answered")
    assert round(t["cost_usd"], 3) == 0.555
