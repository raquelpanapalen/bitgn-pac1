import json

from pac1 import recorder
from types import SimpleNamespace
from pac1.pricing import cost_usd


def test_cost_uses_cached_rate():
    # 1M prompt tokens, half cached, 1M output on gpt-6-luna
    assert cost_usd("gpt-6-luna", 1_000_000, 500_000, 1_000_000) == 0.05 + 0.005 + 0.50
    assert cost_usd("unknown-model", 10, 0, 10) is None


def test_trial_record_roundtrip(tmp_path, monkeypatch):
    monkeypatch.setattr(recorder, "RUNS_DIR", tmp_path)
    run = recorder.RunRecorder("run-1", "bitgn/pac1-dev", "gpt-6-luna", "sys", ["t01"])
    trial = run.trial("t01", "trial-1", "do it")
    attempt = dict(prompt_tokens=0, cached_tokens=0, completion_tokens=0, reasoning_tokens=0, cost_usd=None, error=None)
    trial.add_attempts([SimpleNamespace(**{**attempt, "prompt_tokens": 100, "cached_tokens": 40, "completion_tokens": 10, "cost_usd": 0.001}),
                        SimpleNamespace(**{**attempt, "error": "hit cap"})])
    trial.finish("answered")
    run.write_summary()

    lines = [json.loads(l) for l in trial.path.read_text().splitlines()]
    assert [l["kind"] for l in lines] == ["trial_start", "trial_end"]
    summary = json.loads((run.dir / "summary.json").read_text())
    t = summary["trials"]["t01"]
    assert (t["llm_calls"], t["parse_failures"], t["prompt_tokens"], t["end_reason"]) == (2, 1, 100, "answered")
    assert summary["totals"]["cost_usd"] == 0.001
