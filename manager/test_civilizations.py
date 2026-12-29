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


def test_shared_registry_and_revision(config):
    c = config(
        geography={
            "capabilities": {
                "storage": {
                    "effort": 2,
                    "materials": {"water": 1, "wood": 2},
                    "skill": "carpentry",
                }
            }
        }
    )
    w = island(c)
    owner = w.agents["a001"]
    owner.skill = "farming"
    peer = w.agents["a002"]
    peer.skill = "carpentry"
    do(w, "design", title="Cache", target="storage", message="Measure capacity")
    w.tick = 1
    assert do(w, "test", target="a001-0") == "needs_skill"
    before = dict(peer.inventory)
    assert do(w, "assist", "a002", target="a001-0") == "needs_wood"
    assert peer.inventory == before
    peer.inventory["wood"] = 2
    assert do(w, "assist", "a002", target="a001-0") == "accepted"
    assert peer.inventory["wood"] == 0 and peer.inventory["water"] == 1
    assert (
        do(w, "revise", "a003", title="Copy", target="a001-0", message="retry")
        == "unknown_project"
    )
    assert (
        do(w, "revise", title="Cache II", target="a001-0", message="test load")
        == "accepted"
    )
    revision = w.atlas["projects"]["a001-1"]
    assert revision["revision_of"] == "a001-0" and revision["effort"] == 0
    assert revision["stage"] == "proposed" and not w.atlas["artifacts"]["a001"]


def test_history_pages(config):
    w = island(config()).model_dump()
    log = [
        {
            "actor": "a001",
            "tick": hour,
            "source": "model",
            "location": w["agents"]["a001"]["location"],
            "outcome": "accepted",
            "proposal": {"action": "idea", "title": "Log"},
        }
        for hour in range(1, 103)
    ]
    data = project(w, w, log, 102, "log", page=1)
    assert data["matches"]["A"] == 102
    assert [entry[0] for entry in data["timeline"]["A"]] == [101, 102]
    assert len(project(w, w, log, 102, "first")["timeline"]["A"]) == 1


@pytest.mark.skipif(not os.getenv("TEST_DATABASE_URL"), reason="PostgreSQL required")
def test_shared_matching_and_review(config):
    from .matched import matched, shared_events
    from .validation import validate

    class Gather:
        def __init__(self, c):
            self.config = c

        def decide(self, ctx, schema):
            return (
                '{"action":"gather","resource":"wood","repeat":true,"summary":"Collect"}',
                {
                    "model": self.config.model_for(ctx["id"]),
                    "digest": "pin",
                    "input_tokens": 8,
                    "output_tokens": 8,
                },
            )

    with Store(os.environ["TEST_DATABASE_URL"]) as db:
        runs = []
        for names in (["one", "two"], ["two", "one"]):
            c = config(islands=names)
            w = island(c)
            run = db.create(
                {"version": VERSION, "experiment": c.model_dump()}, w.model_dump()
            )
            runs.append(run)
            for _ in range(2):
                w, events = advance(w, c, Gather(c))
                db.commit(run, w.tick, w.model_dump(), events)
            audit = validate(db, run, 2)
            assert audit["scheduled_rounds"] == 2
            assert all(
                g["routine_turns"] == 2 and g["decisions"] == 4 for g in audit["groups"]
            )
            bad = list(db.events(run))
            bad[0]["usage"]["digest"] = "wrong"
            with pytest.raises(ValueError, match="attribution"):
                list(shared_events(bad, c.model_dump(), w.model_dump()))
        pair = matched(db, *runs, 2)
        assert pair["founders_only"] and len(pair["transitions"]) == 2


def test_original_shared_protocol(config):
    c = config().model_copy(update={"study": "archipelago-v1/006"})
    w = island(c)
    assert "protocol" not in w.atlas
    after, events = advance(w, c, Rest())
    assert all("revision" not in e["observation"]["local"] for e in events)
    assert advance(w, c, Recorded(events)) == (after, events)


@pytest.mark.skipif(not os.getenv("TEST_DATABASE_URL"), reason="PostgreSQL required")
def test_streaming_exports_and_stop(config, monkeypatch):
    import csv
    import io

    from fastapi.testclient import TestClient

    from . import trials

    monkeypatch.setattr(trials, "DSN", os.environ["TEST_DATABASE_URL"])
    monkeypatch.setattr(server, "guard_models", lambda config: None)
    c = config(duration_hours=40)
    w = island(c)
    with Store(trials.DSN) as db:
        run = db.create(
            {"experiment": c.model_dump(), "version": VERSION}, w.model_dump()
        )
        for _ in range(27):
            w, events = advance(w, c, Rest())
            db.commit(run, w.tick, w.model_dump(), events)
    client = TestClient(
        server.app, base_url="http://localhost:8765", headers={"X-Genesis": "1"}
    )
    url = f"/api/runs/{run}"
    events = client.get(url + "/export/json").json()["events"]
    assert "actions" in events[0]["observation"]
    assert len(events) == 270 and events[-1]["tick"] == 27
    csv_rows = list(csv.DictReader(io.StringIO(client.get(url + "/export/csv").text)))
    assert [(int(row["tick"]), row["actor"]) for row in csv_rows] == [
        (e["tick"], e["actor"]) for e in events
    ]
    assert "270 decisions" in client.get(url + "/export/markdown").text
    assert client.get(url + "/metrics").json()["decisions"] == 270

    def interrupt(self, reqs):
        assert client.post(f"/api/trials/{run}/stop").is_success
        return [Rest().decide(*req) for req in reqs]

    monkeypatch.setattr(LocalModels, "decide_many", interrupt)
    assert client.post(f"/api/trials/{run}/step").is_success
    assert client.get(url).json()["state"]["tick"] == 27
    trials.stop.clear()
    trials.pause.clear()


def test_private_method_sale_and_material_validation(config):
    w = island(
        config(
            geography={
                "capabilities": {
                    "storage": {"effort": 1, "materials": {"mineral": 1, "wood": 1}}
                }
            }
        )
    )
    w.atlas["methods"]["a001"] = ["storage"]
    assert (
        do(w, "offer_method", target="a002", title="storage", requested="food")
        == "accepted"
    )
    purchase = {"target": "a001", "title": "storage", "resource": "food"}
    assert do(w, "buy_method", "a002", **purchase) == "no_matching_offer"
    assert "storage" not in w.atlas["methods"].get("a002", [])
    w.tick = 1
    assert do(w, "buy_method", "a003", **purchase) == "invalid_recipient"
    assert (
        do(w, "buy_method", "a002", **{**purchase, "resource": "water"})
        == "no_matching_offer"
    )
    assert do(w, "buy_method", "a002", **purchase) == "accepted"
    assert do(w, "buy_method", "a002", **purchase) == "no_matching_offer"
    assert [w.agents[k].inventory["food"] for k in ("a001", "a002")] == [3, 1]
    assert not w.atlas["artifacts"]["a002"]
    assert do(w, "produce", "a002", target="storage") == "needs_mineral"
    w.tick = 2
    loc = next(
        s for s in w.sites[w.agents["a002"].location].routes if s.startswith("mountain")
    )
    do(w, "move", "a002", target=loc)
    before = w.atlas["minerals"][loc]
    assert do(w, "produce", "a002", target="storage") == "needs_wood"
    assert w.atlas["minerals"][loc] == before
    do(w, "gather", "a002", resource="wood")
    assert do(w, "produce", "a002", target="storage") == "accepted"
    assert w.atlas["minerals"][loc] == before - 1


def test_next_round_reserves_birthdays_and_arrivals(config):
    from genesis.archipelago import reserve_round
    from genesis.engine import exhausted

    c = config(geography={"aging_days": 1}, max_tokens=40960)
    w = island(c)
    w.tick = 23
    w.agents["a001"].age = 17
    w.atlas["passages"]["a002"] = {"arrival": 24}
    w.tokens = 1
    reserve_round(w, c)
    assert w.atlas["next_round_size"] == 10 and exhausted(w, c)
    w.atlas["passages"]["a002"]["arrival"] = 25
    reserve_round(w, c)
    assert w.atlas["next_round_size"] == 9 and not exhausted(w, c)
