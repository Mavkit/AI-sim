import json
from unittest.mock import Mock

import httpx
import pytest

from manager import benchmark as bench


def _reply(action, **kwargs):
    return json.dumps({"summary": "Act", "action": action, **kwargs}), {
        "output_tokens": 12
    }


@pytest.fixture
def model(monkeypatch):
    fake = Mock()
    monkeypatch.setattr(bench, "Ollama", Mock(return_value=fake))
    monkeypatch.setattr(bench, "monotonic", Mock(side_effect=range(40)))
    monkeypatch.setattr(httpx, "get", Mock(side_effect=httpx.ConnectError("offline")))
    return fake


def test_goals_and_metrics(model, monkeypatch):
    model.decide.side_effect = [
        _reply("consume", resource="water"),
        _reply("gather", resource="wood"),
        _reply("move", target="spring"),
        _reply("give", target="a002", resource="food"),
        _reply("move", target="beach"),
        _reply("give", target="a002", resource="water"),
        _reply("accept", target="a002"),
        _reply("move", target="spring"),
        _reply("give", target="a002", resource="food"),
        _reply("move", target="spring"),
    ] * 2

    def sample(size):
        return httpx.Response(
            200,
            request=httpx.Request("GET", "http://localhost"),
            json={
                "models": [
                    {"name": "other", "size": 999},
                    {"name": "tiny", "size": size},
                ]
            },
        )

    monkeypatch.setattr(
        httpx, "get", Mock(side_effect=[sample(i) for i in [5, 12, True, 8] * 5])
    )
    result = bench.benchmark("tiny")
    assert result["calls"] == 20 and result["trials"] == 2
    assert all(value == 1 for value in result["probes"].values())
    assert (
        result.items()
        >= {
            "quality": 1,
            "reliability": 1,
            "latency_ms": 1000,
            "tokens_per_second": 12,
            "memory": 12,
        }.items()
    )
    for call in model.decide.call_args_list:
        assert call.args[0]["self"]["inventory"]["wood"] == 0
        assert call.args[0]["peers"] == {"a002": "Bea"}


def test_validity_and_success_are_independent(model):
    model.decide.side_effect = [
        _reply("consume", resource="water"),
        _reply("gather", resource="water"),  # valid but unavailable
        ("{}", {}),  # invalid, missing token telemetry
        bench.GatewayError("timeout"),
    ] + [bench.GatewayError("timeout")] * 16
    result = bench.benchmark("tiny")
    assert result["quality"] == 0.05
    assert result["reliability"] == 0.1
    assert result["memory"] is None
    assert result["tokens_per_second"] is None


def test_all_calls_failed(model):
    model.decide.side_effect = bench.GatewayError("offline")
    with pytest.raises(RuntimeError, match="no usable"):
        bench.benchmark("tiny")


def test_recommendation():
    models = [
        {"name": "large", "required": 12, "safe": False},
        {"name": "middle", "required": 5, "safe": True},
        {"name": "tiny", "required": 3, "safe": True},
    ]
    scores = {
        "large": {"quality": 1, "reliability": 1, "latency_ms": 5},
        "middle": {"quality": 0.75, "reliability": 1, "latency_ms": 10},
        "tiny": {"quality": 0.5, "reliability": 1, "latency_ms": 2},
    }
    assert bench.recommend(models, scores) == "middle"
    assert bench.recommend(models, {}) is None
    assert bench.recommend(models, scores, "performance") == "tiny"
    assert bench.recommend(models, scores, "intelligence") == "middle"
    assert bench.recommend([{**models[1], "digest": "changed"}], scores) is None
    assert bench.recommend(models[:1], scores) is None
    scores["tiny"]["quality"] = 0
    assert bench.recommend(models[2:], scores) is None


def test_benchmark_does_not_interrupt_study(model):
    from genesis.coordination import exclusive_inference

    with exclusive_inference(), pytest.raises(RuntimeError, match="Another GENESIS"):
        bench.benchmark("one")
    model.decide.assert_not_called()
