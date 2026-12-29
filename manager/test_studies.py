import json
import os
from collections import Counter

import pytest
from fastapi.testclient import TestClient

from genesis.engine import Proposal, advance, apply, exhausted
from genesis.replay import Recorded, verify
from genesis.store import Store
from genesis.world import World, island

from . import server, studies, trials


def test_allocations():
    for template, (_, groups) in studies.TEMPLATES.items():
        req = studies.Study(template=template)
        arms = studies.allocations(req)
        assert studies.allocations(req) == arms
        if template == "004":
            assert len(arms) == 5
            assert all(len(arm) == 20 and len(set(arm.values())) == 1 for arm in arms)
        else:
            assert all(Counter(arm.values()) == groups for arm in arms)
        if template == "005":
            assert all(arms[0][a] != arms[1][a] for a in arms[0])
            assert arms[0] == studies.allocations(studies.Study(template="002"))[0]
    with pytest.raises(ValueError):
        studies.Study(template="005", groups={"a": 5, "b": 4})


def test_qualify(monkeypatch):
    name = "llama3.2:1b"
    digest = studies.REGISTRY[name]["version"]
    row = {"name": name, "digest": digest}
    monkeypatch.setattr(studies.native, "inventory", lambda: {"models": [row]})
    stats = {"trials": 2, "latency_ms": 300, "digest": digest, "accepted": 0.9}
    monkeypatch.setattr(server, "settings", lambda: {"benchmarks": {name: stats}})
    assert studies.qualify({name}) == ({name: digest}, {name: 300})
    with pytest.raises(RuntimeError, match="provenance"):
        studies.qualify({studies.MUNIN})
    stats["digest"] = "obsolete"
    with pytest.raises(RuntimeError, match="benchmark"):
        studies.qualify({name})
    row["digest"] = "obsolete"
    with pytest.raises(RuntimeError, match="differs"):
        studies.qualify({name})


@pytest.fixture
def measured(monkeypatch):
    monkeypatch.setattr(
        studies,
        "qualify",
        lambda names: ({k: "digest" for k in names}, {k: 500 for k in names}),
    )
    return studies.Study(
        template="005",
        groups={"test-a": 2, "test-b": 2},
        decision_interval=1,
        duration_hours=2,
    )


def test_matched_snapshots_replay_and_limits(measured):
    (config, seconds), (other, _) = studies.compile_study(measured, server.BASE)
    assert seconds == 4
    initial = island(config)
    assert initial == island(other)
    assert {a.location for a in initial.agents.values()} == {"beach"}
    initial.sites["beach"].stock["wood"] = 1
    initial.agents["a001"].goal = "private needle"

    class Batch:
        def decide_many(self, requests):
            assert len(requests) == 4
            for ctx, _ in requests:
                assert ctx["site"]["stock"]["wood"] == 1
                assert "test-a" not in json.dumps(ctx) and "digest" not in json.dumps(
                    ctx
                )
                if ctx["id"] != "a001":
                    assert "private needle" not in json.dumps(ctx)
            return [
                ('{"action":"gather","resource":"wood","summary":"collect"}', {})
            ] * 4

    world, events = advance(initial, config, Batch())
    assert Counter(e["outcome"] for e in events) == {"accepted": 1, "unavailable": 3}
    assert advance(initial, config, Recorded(events)) == (world, events)
    assert all(a.turns == 1 for a in world.agents.values())
    assert exhausted(initial, config.model_copy(update={"max_tokens": 4096 * 4 - 1}))
    assert not exhausted(initial, config.model_copy(update={"max_tokens": 4096 * 4}))


def test_consent_and_exit(measured):
    world = island(studies.compile_study(measured, server.BASE)[0][0])
    offer = Proposal(
        action="invite", target="a002", pact="marriage", title="Together", summary="Ask"
    )
    accept = Proposal(action="agree", target="a001", summary="Agree")
    assert apply(world, "a001", offer) == "accepted"
    assert not world.agents["a001"].pacts
    assert apply(world, "a002", accept) == "no_invitation"
    world.tick += 1
    assert apply(world, "a002", accept) == "accepted"
    world = World.model_validate_json(world.model_dump_json())
    assert world.agents["a001"].pacts["a002"]["marriage"] == "Together"
    world.agents["a002"].location = "forest"
    assert (
        apply(
            world,
            "a001",
            Proposal(
                action="leave_pact", target="a002", pact="marriage", summary="Leave"
            ),
        )
        == "accepted"
    )
    assert not any(a.pacts for a in world.agents.values())


@pytest.mark.skipif(not os.getenv("TEST_DATABASE_URL"), reason="PostgreSQL required")
def test_study_launch_pause_export_replay(monkeypatch, measured):
    monkeypatch.setattr(trials, "DSN", os.environ["TEST_DATABASE_URL"])
    monkeypatch.setattr(server, "start_db", lambda: None)
    monkeypatch.setattr(server, "guard_models", lambda config: None)
    monkeypatch.setattr(
        trials.LocalModels,
        "decide_many",
        lambda self, reqs: [
            (
                '{"action":"rest","summary":"wait"}',
                {"model": self.config.assignments[ctx["id"]], "latency_ms": 1250},
            )
            for ctx, _ in reqs
        ],
    )
    client = TestClient(
        server.app, base_url="http://localhost:8765", headers={"X-Genesis": "1"}
    )
    body = measured.model_dump()
    assert client.post("/api/trials/preview", json=body).json()[0]["seconds"] == 4
    one, two = client.post("/api/trials", json=body).json()["ids"]
    assert client.post(f"/api/trials/{one}/step").is_success
    assert client.get(f"/api/runs/{one}").json()["state"]["tick"] == 1
    assert client.get(f"/api/runs/{two}").json()["state"]["tick"] == 0
    assert client.post(f"/api/trials/{one}/start").is_success
    assert client.get(f"/api/runs/{one}/export/json").is_success
    assert len(client.get(f"/api/runs/{one}/comparison?end=2").json()["groups"]) == 2
    with Store(trials.DSN, readonly=True) as db:
        assert verify(db, one, trials.VERSION)["decisions"] == 8
    updated = client.post("/api/trials/preview", json=body).json()[0]
    assert updated["timing_samples"] == 8 and updated["seconds"] == 10
    assert (
        client.post("/api/trials/preview", json={**body, "language": "Danish"}).json()[
            0
        ]["timing_samples"]
        == 0
    )


def test_local_only_and_reviewed_versions(measured):
    from genesis.__main__ import LocalModels

    with pytest.raises(RuntimeError, match="changed"):
        studies.compile_study(
            measured.model_copy(update={"reviewed_versions": {"test-a": "different"}}),
            server.BASE,
        )
    config = studies.compile_study(measured, server.BASE)[0][0]
    config.assignments["a001"] = "provider:unapproved"
    with pytest.raises(ValueError, match="native Ollama"):
        LocalModels(config, allow_external=True)


@pytest.mark.parametrize(
    ("template", "hours", "actors"),
    [("smoke", 24, 5), ("002", 168, 20), ("002", 720, 20)],
)
def test_synthetic_equal_turns_across_restarts(measured, template, hours, actors):
    request = studies.Study(template=template, duration_hours=hours)
    config, _ = studies.compile_study(request, server.BASE)[0]
    world = island(config)

    class Fixed:
        def decide(self, context, schema):
            return '{"action":"rest","summary":"Wait"}', {
                "model": config.assignments[context["id"]]
            }

    while not exhausted(world, config):
        world, events = advance(world, config, Fixed())
        if events:
            assert len(events) == actors
            assert (
                Counter(e["usage"]["model"] for e in events)
                == studies.TEMPLATES[template][1]
            )
        if world.tick % 24 == 0:
            world = World.model_validate_json(world.model_dump_json())
    assert {a.turns for a in world.agents.values()} == {hours // 4}
    assert world.tick == hours
