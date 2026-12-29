import os
from copy import deepcopy

import pytest
from fastapi.testclient import TestClient

from genesis.engine import advance
from genesis.store import Store
from genesis.world import island

from . import server, studies, trials
from .matched import audited


@pytest.mark.parametrize(
    "change",
    [
        "missing",
        "duplicate",
        "misdated",
        "wrong_pin",
        "wrong_model",
        "routine",
        "failure",
    ],
)
def test_invalid_evidence(change):
    config = {
        "assignments": {"a": "x"},
        "model_digests": {"x": "hash"},
        "decision_interval": 4,
    }
    event = {
        "tick": 1,
        "actor": "a",
        "source": "model",
        "outcome": "accepted",
        "usage": {"model": "x", "digest": "hash"},
    }
    bad = deepcopy(event)
    bad["tick"] = 5
    if change == "misdated":
        bad["tick"] = 4
    if change == "wrong_pin":
        bad["usage"]["digest"] = "other"
    if change == "wrong_model":
        bad["usage"]["model"] = "y"
    if change == "routine":
        bad["source"] = "routine"
    if change == "failure":
        bad["outcome"] = "provider_error"
    events = [event, bad]
    if change == "missing":
        events.pop()
    if change == "duplicate":
        events.append(bad)
    with pytest.raises(ValueError):
        list(audited(events, config, 8))


@pytest.mark.skipif(not os.getenv("TEST_DATABASE_URL"), reason="PostgreSQL required")
def test_matching_across_crossover_and_mismatch(monkeypatch):
    monkeypatch.setattr(trials, "DSN", os.environ["TEST_DATABASE_URL"])
    monkeypatch.setattr(trials, "READONLY", True)
    monkeypatch.setattr(
        studies,
        "qualify",
        lambda names: ({n: n + "-pin" for n in names}, {n: 20 for n in names}),
    )
    study = studies.Study(template="005", groups={"one": 2, "two": 2})
    arms = studies.compile_study(study, server.BASE)

    class Fixed:
        def decide(self, context, schema):
            name = config.assignments[context["id"]]
            raw = (
                '{"action":"rest","summary":"private"}'
                if name == "one"
                else '{"action":"gather","resource":"food","summary":"private"}'
            )
            return raw, {"model": name, "digest": config.model_digests[name]}

    ids = []
    with Store(trials.DSN) as db:
        for config, _ in arms:
            world = island(config)
            spec = {"experiment": config.model_dump(), "version": trials.VERSION}
            uid = db.create(spec, world.model_dump())
            ids.append(uid)
            for _ in range(5):
                world, events = advance(world, config, Fixed())
                db.commit(uid, world.tick, world.model_dump(), events)
        fork = db.fork(uid, 5)
        spec["experiment"]["language"] = "Danish"
        mismatch = db.create(spec, island(config).model_dump())
    client = TestClient(server.app, base_url="http://127.0.0.1:8765")
    url = f"/api/runs/{ids[0]}/matched/"
    for wrong in (ids[0], fork, mismatch):
        assert client.get(url + wrong + "?end=5").status_code == 422
    assert client.get(url + uid + "?end=6").status_code == 404
    response = client.get(url + uid + "?end=5")
    assert response.status_code == 200 and "private" not in response.text
    result = response.json()
    assert result["turns_per_actor"] == 2 and result["runs"] == ids
    assert [
        (g["from"], g["to"], g["n"], g["mean_delta"]["inventory_change"])
        for g in result["transitions"]
    ] == [("one", "two", 2, 2), ("two", "one", 2, -2)]
