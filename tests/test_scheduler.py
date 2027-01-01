from pathlib import Path
from threading import Barrier

import pytest

from genesis import scheduler
from genesis.__main__ import LocalModels
from genesis.gateway import GatewayError
from genesis.scheduler import GIB
from genesis.world import Experiment


@pytest.fixture()
def environment(monkeypatch, tmp_path):
    config = Experiment.model_validate_json(Path("experiments/island.json").read_text())
    config.study = "test"
    config.model = "one"
    config.population = 3
    config.assignments = {"a002": "two"}
    config.model_digests = {"one": "digest1", "two": "digest2"}
    host = {
        "models": [
            {"name": k, "required": 4 * GIB, "digest": v}
            for k, v in config.model_digests.items()
        ],
        "available": 8 * GIB,
        "ram": 32 * GIB,
        "pressure": 1,
        "swap_used": 0,
    }
    loaded = {}
    monkeypatch.setattr(scheduler, "PENDING", tmp_path)
    monkeypatch.setattr(scheduler, "_inventory", lambda: host)
    monkeypatch.setattr(scheduler, "_resident", lambda: loaded.copy())
    monkeypatch.setattr(scheduler, "_unload", loaded.pop)
    requests = [
        ({"id": f"a00{i}", "hour": 1, "memory": f"private{i}"}, {}) for i in (1, 2, 3)
    ]
    return config, host, loaded, requests


def test_grouping_isolation_and_partial_resume(environment, monkeypatch, tmp_path):
    config, _, loaded, requests = environment
    calls = []

    def decide(model, context, schema):
        calls.append(context["id"])
        assert context["memory"] == "private" + context["id"][-1]
        loaded[model.model] = {
            "size": 2 * GIB,
            "digest": config.model_digests[model.model],
        }
        if len(calls) == 3:
            raise GatewayError("offline")
        return context["id"], {}

    monkeypatch.setattr("genesis.__main__.Ollama.decide", decide)
    runtime = LocalModels(config, "run")
    answers = runtime.decide_many(requests)
    assert calls == ["a001", "a003", "a002"]
    assert list(loaded) == ["two"]
    assert isinstance(answers[1], GatewayError)
    assert answers[0][1]["cold"] and not answers[2][1]["cold"]
    assert answers[0][1]["memory"] == 2 * GIB
    resumed = LocalModels(config, "run")
    assert [r[0] for r in resumed.decide_many(requests)] == ["a001", "a002", "a003"]
    assert resumed.decide_many(requests)[1][1]["prior_failures"] == 1
    assert calls[-1] == "a002" and len(calls) == 4
    journal = next(tmp_path.iterdir())
    assert "private" not in journal.read_text()
    assert journal.stat().st_mode & 0o077 == 0
    resumed.committed()
    assert not journal.exists()


@pytest.mark.parametrize(
    "field,value",
    [("pressure", 2), ("swap_used", None), ("available", 5 * GIB), ("models", [])],
)
def test_fails_closed(environment, field, value):
    config, host, _, requests = environment
    host[field] = value
    with pytest.raises(RuntimeError):
        LocalModels(config).decide_many(requests)


def test_budget_deadline_and_digest(environment):
    config, _host, loaded, requests = environment
    config.memory_limit_gib = 3
    with pytest.raises(RuntimeError, match="Insufficient memory"):
        LocalModels(config).decide_many(requests)
    config.memory_limit_gib = None
    config.deadline = 1
    with pytest.raises(RuntimeError, match="deadline"):
        LocalModels(config).decide_many(requests)
    config.deadline = None
    loaded["one"] = {"size": 2 * GIB, "digest": "changed"}
    with pytest.raises(RuntimeError, match="changed"):
        LocalModels(config).decide_many(requests)
    config.model_digests.clear()
    with pytest.raises(ValueError, match="pinned"):
        LocalModels(config)


def test_concurrent_warm_requests_and_swap_stop(environment):
    config, host, loaded, requests = environment
    config.concurrency = 4
    config.memory_limit_gib = 6
    loaded["one"] = {"size": 2 * GIB, "digest": "digest1"}
    barrier = Barrier(2, timeout=3)

    def decide(context, schema):
        barrier.wait()
        return context["id"], {}

    runtime = LocalModels(config)
    scheduler = runtime.scheduler
    assert scheduler._capacity("one", host, loaded) == 2
    assert [r[0] for r in scheduler.batch(requests[::2], decide)] == ["a001", "a003"]
    host["swap_used"] = GIB
    with pytest.raises(RuntimeError, match="Swap"):
        runtime.decide_many(requests)


def test_observer_headroom_and_version(environment):
    config, _, loaded, _ = environment
    config.observer_model = "two"
    loaded["one"] = {"size": 2 * GIB, "digest": "digest1"}
    runtime = LocalModels(config)
    runtime.scheduler.previous = "one"
    runtime.committed(23)
    assert "one" in loaded
    with pytest.raises(RuntimeError, match="Insufficient memory"):
        scheduler.check_observer("two", "digest2", 5)
    runtime.committed(24)
    assert not loaded
    scheduler.check_observer("two", "digest2", 5)
    with pytest.raises(RuntimeError, match="changed"):
        scheduler.check_observer("two", "old", 5)


def test_block_other_native_clients_during_study(environment, monkeypatch):
    from genesis.coordination import exclusive_inference

    config, _, _, requests = environment
    runtime = LocalModels(config)

    def unexpected(*args):
        pytest.fail("No call should reach the daemon")

    monkeypatch.setattr(scheduler, "_resident", unexpected)
    with exclusive_inference():
        with pytest.raises(RuntimeError, match="Another GENESIS"):
            runtime.decide_many(requests)
        with pytest.raises(RuntimeError, match="Another GENESIS"):
            runtime.scheduler.release()


def test_shared_load_order_and_delayed_release(environment, monkeypatch):
    from genesis.world import Geography

    config, host, loaded, requests = environment
    config.geography = Geography()
    host["models"][1]["required"] = 5 * GIB
    calls = []

    def decide(ctx, schema):
        name = config.model_for(ctx["id"])
        loaded[name] = {"size": GIB, "digest": config.model_digests[name]}
        calls.append(name)
        return ctx["id"], {}

    def unload(name):
        loaded.pop(name)
        host["available"] = 5 * GIB

    monkeypatch.setattr(scheduler, "_unload", unload)
    monkeypatch.setattr(
        scheduler, "sleep", lambda seconds: host.update(available=8 * GIB)
    )
    results = scheduler.Scheduler(config, None).batch(requests, decide)
    assert calls == ["two", "one", "one"]
    assert [answer for answer, _ in results] == ["a001", "a002", "a003"]


def test_retry_cold_only_after_memory_is_released(environment, monkeypatch):
    config, host, loaded, requests = environment
    runtime = LocalModels(config)
    loaded["one"] = {"size": GIB, "digest": "digest1"}
    host["available"] = 4 * GIB
    monkeypatch.setattr(scheduler, "sleep", lambda _: None)
    with pytest.raises(scheduler.CapacityError):
        runtime.decide_many(requests[:1])
    assert loaded == {}
    loaded["one"] = {"size": GIB, "digest": "digest1"}

    def release(name):
        loaded.pop(name)
        host["available"] = 7 * GIB

    monkeypatch.setattr(scheduler, "_unload", release)
    monkeypatch.setattr(runtime, "_request", lambda *_: ("{}", {}))
    assert runtime.decide_many(requests[:1])[0][1]["cold"]


def test_006e_retry_only_missing_and_stop_on_persistent_failure(environment):
    from genesis.generations import EXTENDED

    config, _, _, requests = environment
    config.study = EXTENDED
    calls = []

    def decide(ctx, schema):
        key = ctx["id"]
        calls.append(key)
        if key == "a002" or (key == "a001" and calls.count(key) == 1):
            raise GatewayError("Invalid Ollama response", 1)
        return key, {}

    answers = LocalModels(config, "run").scheduler.batch(requests, decide)
    assert (
        calls.count("a001") == 2
        and calls.count("a002") == 3
        and calls.count("a003") == 1
    )
    assert answers[0][1]["prior_failures"] == 1 and isinstance(answers[1], GatewayError)

    def recover(ctx, schema):
        assert ctx["id"] == "a002"
        return "done", {}

    resumed = LocalModels(config, "run").scheduler.batch(requests, recover)
    assert resumed[1][1]["prior_failures"] == 3
    assert resumed[::2] == answers[::2]


def test_extended_output_limit_preserves_partial_round(environment, monkeypatch):
    from genesis.__main__ import VERSION
    from genesis.generations import DESIGN, EXTENDED

    config, _, _, requests = environment
    config.study = DESIGN
    assert LocalModels(config).models["one"].options["num_predict"] == 192
    config.study = EXTENDED
    runtime = LocalModels(config, "pending")

    def old_answer(context, schema):
        if context["id"] == "a002":
            raise GatewayError("length")
        return "original", {"model": "one"}

    runtime.scheduler.batch(requests, old_answer)

    def complete(model, context, schema):
        assert context["id"] == "a002"
        assert model.options["num_ctx"] == 6144
        assert model.options["num_predict"] == 512
        return "complete", {"output_tokens": 250}

    monkeypatch.setattr("genesis.__main__.Ollama.decide", complete)
    resumed = LocalModels(config, "pending")
    assert all(m.options["num_predict"] == 512 for m in resumed.models.values())
    answers = resumed.decide_many(requests)
    assert [r[0] for r in answers] == ["original", "complete", "original"]
    assert answers[1][1]["num_predict"] == 512
    assert "num_predict" not in answers[0][1]
    assert VERSION["options"]["num_predict"] == 192

    assert answers[1][1]["num_ctx"] == 6144
    assert resumed.scheduler.context_window == 6144
    config.max_tokens = 999999
    assert LocalModels(config).models["one"].options["num_ctx"] == config.context_limit


@pytest.mark.parametrize(
    "civic,free,expected",
    [
        (True, 12, [(8192, 1024), (12288, 1536)]),
        (True, 7, [(6144, 1024), (6144, 1536)]),
        (False, 12, [(6144, 512)] * 2),
    ],
)
def test_civic_recovery_isolated(environment, monkeypatch, civic, free, expected):
    from genesis import ecology

    config, host, _, requests = environment
    config.study = ecology.CIVIC if civic else ecology.AID
    host["available"] = free * GIB
    calls = []

    def decide(model, context, schema):
        actor = context["id"]
        calls.append((actor, model.options["num_ctx"], model.options["num_predict"]))
        if actor == "a001" and len(calls) < 4:
            err = GatewayError("limit", 1)
            err.truncated = True
            raise err
        return actor, {}

    monkeypatch.setattr("genesis.__main__.Ollama.decide", decide)
    runtime = LocalModels(config, "pending")
    answers = runtime.decide_many(requests)
    assert calls == [
        ("a001", 6144, 512),
        ("a003", 6144, 512),
        *(("a001", *opts) for opts in expected),
        ("a002", 6144, 512),
    ]
    assert answers[0][1]["prior_failures"] == 2
    assert answers[0][1]["num_ctx"] == expected[-1][0]
    assert runtime.models["one"].options["num_predict"] == 512
    assert runtime.models["one"].options["num_ctx"] == 6144
    assert [r[0] for r in LocalModels(config, "pending").decide_many(requests)] == [
        "a001",
        "a002",
        "a003",
    ]
    assert len(calls) == 5


def test_civic_transport_stop_and_resume(environment):
    from genesis import ecology

    config, _, _, requests = environment
    config.study = ecology.CIVIC

    def offline(ctx, schema):
        if ctx["id"] == "a002":
            raise GatewayError("Ollama unavailable", 2)
        return ctx["id"], {}

    first = LocalModels(config, "pending").scheduler.batch(requests, offline)
    assert isinstance(first[1], GatewayError)

    def restored(ctx, schema):
        assert ctx["id"] == "a002"
        return "ok", {}

    second = LocalModels(config, "pending").scheduler.batch(requests, restored)
    assert first[::2] == second[::2]
    assert second[1][1]["prior_failures"] == 6
