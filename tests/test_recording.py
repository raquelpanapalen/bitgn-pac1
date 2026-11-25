import json

from pac1 import recorder
from pac1.agent.llm import Attempt
from pac1.pricing import cost_usd


def test_cost_uses_cached_rate():
    # 1M prompt tokens, half cached, 1M output on gpt-6-luna
    assert cost_usd("gpt-6-luna", 1_000_000, 500_000, 1_000_000) == 0.05 + 0.005 + 0.50
    assert cost_usd("unknown-model", 10, 0, 10) is None


def test_trial_record_roundtrip(tmp_path, monkeypatch):
    monkeypatch.setattr(recorder, "RUNS_DIR", tmp_path)
    run = recorder.RunRecorder("run-1", "bitgn/pac1-dev", "gpt-6-luna", "sys", ["t01"])
    trial = run.trial("t01", "trial-1", "do it")
    trial.add_attempts([Attempt(elapsed_ms=5, prompt_tokens=100, cached_tokens=40, completion_tokens=10, cost_usd=0.001),
                        Attempt(elapsed_ms=5, error="hit cap")])
    trial.finish("answered")
    run.write_summary()

    lines = [json.loads(l) for l in trial.path.read_text().splitlines()]
    assert [l["kind"] for l in lines] == ["trial_start", "trial_end"]
    summary = json.loads((run.dir / "summary.json").read_text())
    t = summary["trials"]["t01"]
    assert (t["llm_calls"], t["parse_failures"], t["prompt_tokens"], t["end_reason"]) == (2, 1, 100, "answered")
    assert summary["totals"]["cost_usd"] == 0.001
