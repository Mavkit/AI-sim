import json
import os
from copy import deepcopy
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from genesis import scheduler
from genesis.store import Store
from genesis.world import island

from . import research, server, studies, trials
from .comparison import compare

SPEC = {"model": "llama3.2:1b", "assignments": {"b": "qwen3:8b"}}
INITIAL = {
    "tick": 0,
    "agents": {
        key: {
            "name": key,
            "traits": {"trust": i / 2},
            "inventory": {"wood": 1},
            "bonds": {},
        }
        for i, key in enumerate("abc")
    },
}
STATE = deepcopy(INITIAL)
STATE["tick"] = 2
STATE["agents"]["a"]["inventory"]["wood"] = 3
for source, target in (("a", "b"), ("b", "a")):
    STATE["agents"][source]["bonds"][target] = {"trust": 18, "affinity": 20}
EVENTS = [
    {
        "actor": "a",
        "outcome": "accepted",
        "proposal": {"action": "accept"},
        "usage": {"latency_ms": 5, "cold": True, "memory": 2**20},
    },
    {"actor": "a", "outcome": "insufficient_inventory", "proposal": {"action": "give"}},
    {"actor": "a", "outcome": "insufficient_inventory", "proposal": {"action": "give"}},
    {"actor": "b", "outcome": "provider_error", "proposal": None},
    {
        "actor": "b",
        "outcome": "accepted",
        "proposal": {"action": "enlist", "organization": "c"},
        "organization_after": {"ratified_at": 2, "kind": "enterprise"},
    },
    {
        "actor": "b",
        "outcome": "accepted",
        "proposal": {"action": "support", "organization": "c"},
        "organization_before": {
            "motion": {"rule": "elect", "target": "a", "proposed_at": 1}
        },
        "organization_after": {"leader": "a"},
    },
    {
        "actor": "a",
        "outcome": "expired",
        "source": "governance",
        "proposal": {"action": "motion_expired"},
    },
]


def test_inactive_members_included_and_transitions_credited():
    result = compare(SPEC, INITIAL, STATE, iter(EVENTS), 0)
    a, b = result["groups"]
    assert a["n"] == 2 and b["n"] == 1
    m = a["metrics"]
    assert m["inventory"] == m["median_inventory"] == 2
    assert m["inventory_change"] == 1 and m["inventory_gini"] == 0.25
    assert m["friends"] == m["trades"] == m["elections_won"] == m["enterprises"] == 0.5
    assert m["repeat_rejections"] == 0.5 and m["decisions"] == 1.5
    assert m["latency_ms"] == 5 and m["peak_memory_mib"] == m["cold_fraction"] == 1
    assert m["decisions_per_wall_second"] is None
    assert b["metrics"]["failures"] == 1 and b["metrics"]["rejected"] == 0
    assert b["metrics"]["peak_memory_mib"] is None
    filtered = compare(
        SPEC,
        INITIAL,
        STATE,
        EVENTS,
        5,
        trait="trust",
        developer="Meta",
        lineage="Llama 3.2",
        action="give",
    )
    assert [r["actor"] for r in filtered["people"]] == ["c"]
    assert filtered["groups"][0]["metrics"]["enterprises"] == 0
    assert filtered["inventory_friends_pearson"] is None
    assert "motion_expired" not in filtered["facets"]["action"]


def test_agreements_orders_and_retry_evidence():
    state = deepcopy(STATE)
    for key, peer in (("a", "b"), ("b", "a")):
        state["agents"][key]["pacts"] = {peer: {"alliance": "Protect shared supplies"}}
    events = [
        {
            "actor": "a",
            "outcome": "accepted",
            "proposal": {"action": "fulfill"},
            "order_before": {"action": kind},
            "usage": {"prior_failures": 2, "attempts": 2},
        }
        for kind in ("hire", "vend")
    ]
    group = compare(SPEC, INITIAL, state, events, 10, actor="a")["groups"][0]["metrics"]
    assert group["alliance"] == group["paid_jobs"] == group["trades"] == 1
    assert group["romance"] == 0 and group["failures"] == 6


def test_only_anonymous_metrics_reach_observer(monkeypatch, tmp_path):
    monkeypatch.setattr(research, "REPORTS", tmp_path)
    uid = uuid4()
    monkeypatch.setattr(scheduler, "check_observer", lambda *args: None)
    monkeypatch.setattr(
        studies, "qualify", lambda names: ({"gpt-oss:20b": "digest"}, {})
    )
    monkeypatch.setattr(
        research, "measure", lambda *_: compare(SPEC, INITIAL, STATE, EVENTS, 1)
    )
    citation = "G1.inventory"
    seen = []

    def decide(self, context, schema):
        assert "qwen" not in str(context)
        assert all(isinstance(v, int | float) for v in context["facts"].values())
        assert context["facts"]["G1.engine_acceptance_fraction"] == 0.3333
        assert "G1.acceptance_fraction" not in context["facts"]
        seen.append(context)
        return json.dumps(
            {
                "notes": [
                    {
                        "category": "hypothesis",
                        "text": "Does repetition change inventory?",
                        "citations": [citation],
                    }
                ]
            }
        ), {}

    monkeypatch.setattr(research.Ollama, "decide", decide)
    research.scheduled(str(uid), 23, "gpt-oss:20b", False)
    assert not seen
    for _ in range(2):
        research.scheduled(str(uid), 48, "gpt-oss:20b", True)
    assert len(seen) == 2
    result = research.saved(uid, 24, 48)
    assert result["prompt_version"] == "observer-v2"
    assert result["notes"][0] == {
        "category": "observed",
        "text": "Decisions accepted by the engine · G1 33.33%, G2 66.67%",
        "citations": ["G1.engine_acceptance_fraction", "G2.engine_acceptance_fraction"],
    }
    assert result["notes"][-1]["category"] == "hypothesis"
    assert result["observed"][citation] == 2 and result["digest"] == "digest"
    assert research.saved(uid, 0, 48)["end"] == 48
    with pytest.raises(RuntimeError, match="changed"):
        research.analyze(uid, research.Request(start=0, end=48), digest="changed")
    citation = "G9.invented"
    with pytest.raises(ValueError, match="citation"):
        research.analyze(uid, research.Request(start=0, end=48))


def test_observer_requires_writable_idle_local_manager(monkeypatch):
    client = TestClient(server.app, base_url="http://127.0.0.1:8765")
    path = f"/api/runs/{uuid4()}/observer"
    body = {"start": 0, "end": 24}
    assert client.post(path, json=body).status_code == 403
    client.headers["X-Genesis"] = "1"
    monkeypatch.setattr(trials, "READONLY", True)
    assert client.post(path, json=body).status_code == 403
    monkeypatch.setattr(trials, "READONLY", False)
    with trials.gate:
        assert client.post(path, json=body).status_code == 409
    assert client.post(path, json={**body, "end": 0}).status_code == 422


@pytest.mark.skipif(not os.getenv("TEST_DATABASE_URL"), reason="PostgreSQL required")
def test_checkpoint_and_window(monkeypatch):
    monkeypatch.setattr(trials, "DSN", os.environ["TEST_DATABASE_URL"])
    config = server.BASE
    state = island(config).model_dump()
    with Store(trials.DSN) as db:
        uid = db.create({"experiment": config.model_dump()}, state)
        for tick in (1, 2):
            db.commit(
                uid,
                tick,
                {**state, "tick": tick},
                [{**EVENTS[0], "actor": "a001", "tick": tick}],
            )
    client = TestClient(server.app, base_url="http://127.0.0.1:8765")
    prefix = f"/api/runs/{uid}"
    result = client.get(prefix + "?tick=1").json()
    assert result["state"]["tick"] == 1 and len(result["events"]) == 1
    assert result["models"]["a001"] == config.assignments.get("a001", config.model)
    data = client.get(prefix + "/comparison?start=1&end=2&actor=a001").json()
    assert data["people"][0]["decisions"] == 1
    assert client.get(prefix + "/comparison?start=2&end=1").status_code == 422
    assert client.get(prefix + "/comparison?start=1&end=3").status_code == 404


@pytest.mark.parametrize(
    "category,text",
    [
        ("interpretation", "Model A leads."),
        ("hypothesis", "Group 1 has higher social acceptance."),
        ("hypothesis", "First? Second?"),
    ],
)
def test_observer_cannot_supply_observed_results(category, text):
    with pytest.raises(ValueError):
        research.Note(category=category, text=text, citations=["G1.inventory"])
