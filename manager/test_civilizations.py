import json
import os

import pytest

from genesis.__main__ import VERSION, LocalModels
from genesis.engine import Proposal, advance, apply, available, prepare_turn
from genesis.gateway import build_messages
from genesis.replay import Recorded, verify
from genesis.report import markdown
from genesis.store import Store
from genesis.world import World, island

from . import server, studies
from .civilizations import project


@pytest.fixture
def config(monkeypatch):
    monkeypatch.setattr(
        studies,
        "qualify",
        lambda names: ({k: "pin" for k in names}, {k: 100 for k in names}),
    )

    def compile(**opts):
        request = studies.Study(
            template="006", inhabitants=2, decision_interval=1, **opts
        )
        ((c, _),) = studies.compile_study(request, server.BASE)
        return c

    return compile


class Rest:
    def decide(self, context, schema):
        return '{"action":"rest","summary":"wait"}', {
            "input_tokens": 10,
            "output_tokens": 5,
        }


def do(w, action, actor="a001", **kwargs):
    return apply(w, actor, Proposal(action=action, summary="test", **kwargs))


def test_matched_world_and_private_prompts(config):
    c = config(duration_hours=87600)
    w = island(c)
    assert len(set(c.assignments.values())) == len(w.atlas["homes"]) == 5
    assert len(w.sites) == 30
    assert island(config(islands=list(reversed(studies.INTERNATIONAL)))) == w
    assert island(config(assignment_seed=99)).atlas["homes"] != w.atlas["homes"]
    for actor, person in w.agents.items():
        counterpart = w.agents["a001" if int(actor[1:]) % 2 else "a002"]
        assert person.traits == counterpart.traits and person.skill == counterpart.skill
        assert person.inventory == counterpart.inventory
        assert w.sites[person.location].stock == w.sites[counterpart.location].stock
        ctx = prepare_turn(w, c, actor)
        prompt = json.dumps(build_messages(ctx, available(ctx)))
        assert len(ctx["peers"]) == 1
        assert not any(tag in prompt for tag in studies.INTERNATIONAL)
        assert not any(
            site in prompt for site in w.atlas["coasts"] if site != person.location
        )
        assert all(
            word not in prompt
            for word in (
                "water transport",
                "Observe independent",
                "first_contact",
                "travel",
                "origins",
                "assignment_seed",
            )
        )
    assert do(w, "move", target=w.agents["a003"].location) == "unreachable"
    assert do(w, "say", target="a003", message="hello") != "accepted"
    assert do(w, "teach", target="a003", title="navigation") != "accepted"
    assert do(w, "travel", target="east") != "accepted"


def test_rest_and_repeated_model(config):
    c = config(islands=["local", "local"])
    w = island(c)
    log = []
    for _ in range(24):
        previous = World.model_validate_json(w.model_dump_json())
        w, events = advance(previous, c, Rest())
        assert advance(previous, c, Recorded(events)) == (w, events)
        log.extend(events)
    assert not w.atlas["contacts"] and not w.atlas["disputes"]
    assert {a.turns for a in w.agents.values()} == {24}
    report = project(island(c).model_dump(), w.model_dump(), log, 30)
    assert len(report["rows"]) == 2 and not report["timeline"]
    assert report["rows"]["A"]["token charge"] == 720


def test_research_and_contact(config):
    c = config(geography={"distance": 2})
    w = island(c)
    a = w.atlas
    assert (
        do(w, "design", title="Impossible", target="teleport", message="test")
        == "accepted"
    )
    assert a["projects"]["a001-0"]["stage"] == "unsupported"
    w.tick = 1
    assert do(w, "produce", target="a001-0") != "accepted"
    do(
        w,
        "design",
        title="Carrier",
        target="water transport",
        message="check flotation",
    )
    assert do(w, "test", target="a001-1") == "too_early"
    w.tick = 2
    assert do(w, "test", target="a001-1") == "needs_wood"
    w.agents["a001"].inventory["wood"] = 4
    do(w, "test", target="a001-1")
    assert do(w, "produce", target="a001-1") != "accepted"
    w.tick = 4
    do(w, "test", target="a001-1")
    assert a["projects"]["a001-1"]["stage"] == "validated"
    assert do(w, "travel", target="east") != "accepted"
    w.tick = 5
    assert do(w, "produce", target="a001-1") == "accepted"
    assert do(w, "teach", target="a002", title="water transport") != "accepted"
    w.tick = 6
    do(w, "produce", target="a001-1")
    assert do(w, "teach", target="a002", title="water transport") == "accepted"
    assert do(w, "travel", "a002", target="east") != "accepted"
    w.tick = 7
    assert do(w, "travel", target="east") == "accepted"
    w, _ = advance(w, c, Rest())
    assert not w.atlas["contacts"]
    w, log = advance(w, c, Rest())
    assert len(w.atlas["contacts"]) == 1 and log[0]["first_contact"]
    assert len(w.atlas["visited"]["a002"]) == 1
    assert "first encounter" in markdown("example", {}, w.model_dump(), log)
    peer = next(iter(w.atlas["contacts"].values()))["witness"]
    assert do(w, "contest", target=peer) == "no_dispute"
    assert do(w, "dispute", target=peer) == "accepted"
    assert do(w, "contest", target=peer) == "accepted"
    assert w.atlas["claims"]


def test_growth(config):
    c = config(geography={"growth": True, "limit": 11})
    w = island(c)
    assert do(w, "parent", target="a002") == "no_family"
    do(w, "invite", target="a002", pact="family", title="Household")
    w.tick = 1
    do(w, "agree", "a002", target="a001")
    assert do(w, "parent", target="a002") == "accepted"
    assert do(w, "parent", target="a002") == "population_limit"
    assert not w.agents["a011"].memories
    assert c.model_for("a011") == c.model_for("a001")
    w, events = advance(w, c, Rest())
    assert len(events) == 10
    project(island(c).model_dump(), w.model_dump(), events, 1)


def test_no_external_models(config):
    with pytest.raises(ValueError, match="native Ollama"):
        LocalModels(config(islands=["provider:remote", "local"]))


def test_checkpoint_fork(config):
    if not os.environ.get("TEST_DATABASE_URL"):
        pytest.skip("requires PostgreSQL")
    c = config()
    w = island(c)
    with Store(os.environ["TEST_DATABASE_URL"]) as db:
        run = db.create(
            {"experiment": c.model_dump(), "version": VERSION}, w.model_dump()
        )
        for _ in range(2):
            w, events = advance(w, c, Rest())
            db.commit(run, w.tick, w.model_dump(), events)
        assert verify(db, run, VERSION)["verified_checkpoints"] == 3
        fork = db.fork(run, 1)
        assert verify(db, fork, VERSION)["verified_checkpoints"] == 2


def test_routine_and_failure(config):
    c = config()
    w = island(c)
    w.agents["a001"].routine = "wood"
    after, events = advance(w, c, Rest())
    assert sum(e["source"] == "routine" for e in events) == 1
    assert advance(w, c, Recorded(events)) == (after, events)
    w.tick = 1
    do(w, "design", title="Trial", target="agriculture", message="test yield")
    w.agents["a001"].inventory["wood"] = 2
    for t in (2, 3):
        w.tick = t
        do(w, "test", target="a001-1")
    assert w.atlas["projects"]["a001-1"]["stage"] == "failed"
    assert do(w, "produce", target="a001-1") != "accepted"


@pytest.mark.skipif(not os.getenv("TEST_DATABASE_URL"), reason="PostgreSQL required")
def test_shared_control_and_evidence(config, monkeypatch):
    from fastapi.testclient import TestClient

    from . import trials

    monkeypatch.setattr(trials, "DSN", os.environ["TEST_DATABASE_URL"])
    monkeypatch.setattr(server, "start_db", lambda: None)
    monkeypatch.setattr(server, "guard_models", lambda config: None)

    def batch(self, requests):
        trials.pause.set()
        return [Rest().decide(*req) for req in requests]

    monkeypatch.setattr(LocalModels, "decide_many", batch)
    client = TestClient(
        server.app, base_url="http://localhost:8765", headers={"X-Genesis": "1"}
    )
    body = {
        "template": "006",
        "duration_hours": 87600,
        "inhabitants": 2,
        "decision_interval": 1,
    }
    run = client.post("/api/trials", json=body).json()["id"]
    url = f"/api/trials/{run}/start"
    assert client.post(url).status_code == 409
    for hour in [1, 2]:
        assert client.post(url + "?approved=true").is_success
        data = client.get(f"/api/runs/{run}/civilizations?end={hour}").json()
        assert len(data["rows"]) == 5
        assert data["rows"]["A"]["decisions"] == hour
    for kind in ["csv", "json", "markdown"]:
        assert client.get(f"/api/runs/{run}/export/{kind}").is_success
