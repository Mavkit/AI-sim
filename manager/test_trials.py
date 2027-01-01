import os
from unittest.mock import Mock
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from . import server, trials

payload = {
    "name": "Controlled trial",
    "population": 3,
    "seed": 5,
    "duration_hours": 5,
    "decision_interval": 1,
    "max_decisions": 12,
}


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(trials, "READONLY", False)
    monkeypatch.setattr(server, "start_db", Mock())
    monkeypatch.setattr(server, "guard_models", Mock())
    monkeypatch.setattr(
        server, "settings", lambda: {"default_model": "simulated", "assignments": {}}
    )
    return TestClient(
        server.app, base_url="http://127.0.0.1:8765", headers={"X-Genesis": "1"}
    )


def test_read_only(client, monkeypatch):
    monkeypatch.setattr(trials, "READONLY", True)
    for path in ("install", "delete", "trials", f"trials/{uuid4()}/start"):
        assert client.post("/api/" + path, json={}).status_code == 403
    with (
        pytest.raises(WebSocketDisconnect),
        client.websocket_connect(
            "/api/watch", headers={"Origin": "https://other.example"}
        ),
    ):
        pass


def test_notification(client, monkeypatch):
    from itertools import count

    counter = count()
    monkeypatch.setattr(
        trials, "recent", lambda: [{"id": "test", "tick": next(counter)}]
    )
    with client.websocket_connect(
        "/api/watch", headers={"Origin": "http://127.0.0.1:8765", "host": "127.0.0.1"}
    ) as socket:
        assert socket.receive_json() == {"id": "test", "tick": 1}


@pytest.mark.skipif(not os.getenv("TEST_DATABASE_URL"), reason="PostgreSQL required")
def test_lifecycle(client, monkeypatch):
    monkeypatch.setattr(trials, "DSN", os.environ["TEST_DATABASE_URL"])

    def decide(*args):
        trials.pause.set()
        return '{"action":"rest","summary":"Wait"}', {}

    monkeypatch.setattr(trials.LocalModels, "decide", decide)
    assert (
        client.post("/api/trials", json={**payload, "population": 101}).status_code
        == 422
    )
    uid = client.post("/api/trials", json=payload).json()["id"]
    assert client.get("/api/runs").json()[0]["id"] == uid
    url = f"/api/trials/{uid}/"
    assert client.post(url + "start").is_success
    assert client.get("/api/trials").json()["runs"][0]["tick"] == 1
    assert client.post(url + "step").is_success
    result = client.get("/api/runs/" + uid).json()
    assert result["state"]["tick"] == 2 and len(result["events"]) == 6
    monkeypatch.setattr(
        trials.LocalModels,
        "decide",
        lambda *args: ('{"action":"rest","summary":"Done"}', {}),
    )
    assert client.post(url + "start").is_success
    assert client.get("/api/trials").json()["runs"][0]["finished"]
    assert client.post(url + "start").status_code == 409
    assert client.post(url + "pause").status_code == 409


@pytest.mark.skipif(not os.getenv("TEST_DATABASE_URL"), reason="PostgreSQL required")
def test_research(client, monkeypatch):
    from genesis.replay import verify

    monkeypatch.setattr(trials, "DSN", os.environ["TEST_DATABASE_URL"])
    monkeypatch.setattr(
        trials.LocalModels,
        "decide",
        lambda *args: ('{"action":"rest","summary":"Observe"}', {}),
    )
    uid = client.post("/api/trials", json=payload).json()["id"]
    assert client.post(f"/api/trials/{uid}/start").is_success
    root = f"/api/runs/{uid}"
    assert client.post(root + "/fork", json={"tick": 5}).status_code == 404
    child = client.post(root + "/fork", json={"tick": 2}).json()["id"]
    assert client.get(root + "/metrics").json()["accepted"] == 12
    assert client.post(f"/api/trials/{child}/step").is_success
    data = client.get(f"/api/runs/{child}/export/json").json()
    assert data["config"]["parent"] == {"id": uid, "tick": 2}
    assert len(data["events"]) == 9
    assert len(client.get(root + "/export/csv").text.splitlines()) == 13
    assert "12 decisions" in client.get(root + "/export/markdown").text
    with trials.Store(trials.DSN, readonly=True) as db:
        assert verify(db, uid, trials.VERSION)["verified_checkpoints"] == 5
        assert verify(db, child, trials.VERSION)["verified_checkpoints"] == 4
    monkeypatch.setattr(trials, "READONLY", True)
    assert client.post(root + "/fork", json={"tick": 2}).status_code == 403


@pytest.mark.skipif(not os.getenv("TEST_DATABASE_URL"), reason="PostgreSQL required")
def test_intervention_replay(client, monkeypatch):
    from genesis.replay import verify

    monkeypatch.setattr(trials, "DSN", os.environ["TEST_DATABASE_URL"])
    monkeypatch.setattr(
        trials.LocalModels,
        "decide",
        lambda *args: ('{"action":"rest","summary":"Waiting"}', {}),
    )
    uid = client.post("/api/trials", json=payload).json()["id"]
    body = {
        "tick": 0,
        "change": {"location": "spring", "resource": "water", "quantity": 0},
    }
    child = client.post(f"/api/runs/{uid}/fork", json=body).json()["id"]
    assert client.post(f"/api/trials/{child}/step").is_success
    assert (
        client.get(f"/api/runs/{uid}").json()["state"]["sites"]["spring"]["stock"][
            "water"
        ]
        == 200
    )
    metrics = client.get(f"/api/runs/{child}/metrics").json()
    assert metrics["decisions"] == 3 and metrics["interventions"] == 1
    with trials.Store(trials.DSN, readonly=True) as db:
        assert verify(db, child, trials.VERSION)["verified_checkpoints"] == 2
        event = next(db.events(child))
        assert (
            event["source"] == "researcher"
            and event["before"] == 200
            and event["after"] == 0
        )
    body["change"]["location"] = "unknown"
    assert client.post(f"/api/runs/{uid}/fork", json=body).status_code == 422


@pytest.mark.skipif(not os.getenv("TEST_DATABASE_URL"), reason="PostgreSQL required")
def test_digest(client, monkeypatch, capsys):
    from genesis.__main__ import main

    monkeypatch.setattr(trials, "DSN", os.environ["TEST_DATABASE_URL"])
    monkeypatch.setattr(
        trials.LocalModels,
        "decide",
        lambda *args: ('{"action":"rest","summary":"Waiting"}', {}),
    )
    uid = client.post(
        "/api/trials",
        json={
            **payload,
            "duration_hours": 168,
            "max_decisions": 600,
            "decision_interval": 24,
        },
    ).json()["id"]
    url = f"/api/runs/{uid}/periods/"
    assert client.get(url + "2").status_code == 422
    assert client.get(url + "1").status_code == 409
    assert client.post(f"/api/trials/{uid}/start").is_success
    monkeypatch.setattr(trials, "READONLY", True)
    assert client.get(url + "1").text.count("# Day ") == 7
    response = client.get(url + "7")
    assert "attachment" in response.headers["content-disposition"]
    assert response.text.startswith("# Week 1")
    monkeypatch.setenv("DATABASE_URL", trials.DSN)
    monkeypatch.setattr("sys.argv", ["genesis", "digest", uid, "--days", "7"])
    assert main() == 0
    assert capsys.readouterr().out == response.text


@pytest.mark.skipif(not os.getenv("TEST_DATABASE_URL"), reason="PostgreSQL required")
def test_scenarios(client, monkeypatch):
    from genesis.replay import verify

    monkeypatch.setattr(trials, "DSN", os.environ["TEST_DATABASE_URL"])
    monkeypatch.setattr(
        trials.LocalModels,
        "decide",
        lambda *args: ('{"action":"rest","summary":"Wait"}', {}),
    )
    templates = client.get("/api/trials").json()["templates"]
    assert templates[0]["id"] == "island" and len(templates) == 7
    assert (
        client.post(
            "/api/trials", json={**payload, "template": "../outside"}
        ).status_code
        == 422
    )
    for row in templates[2:]:
        scenario = row.pop("id")
        assert row.pop("fixed_population")
        body = {**row, "template": scenario, "decision_style": "menu"}
        assert (
            client.post("/api/trials", json={**body, "population": 1}).status_code
            == 422
        )
        if scenario in ("tribes", "mars"):
            assert (
                client.post(
                    "/api/trials", json={**body, "duration_hours": 1}
                ).status_code
                == 422
            )
        uid = client.post("/api/trials", json=body).json()["id"]
        assert client.post(
            f"/api/trials/{uid}/" + ("start" if scenario == "tribes" else "step")
        ).is_success
        with trials.Store(trials.DSN, readonly=True) as db:
            spec, state = db.load(uid)
            assert spec["experiment"]["model"] == "simulated"
            assert state["decision_style"] == "menu"
            assert (
                verify(db, uid, trials.VERSION)["verified_checkpoints"]
                == state["tick"] + 1
            )
        if scenario == "corporation":
            uid = client.post(
                "/api/trials", json={**body, "institutions": False}
            ).json()["id"]
            assert not client.get("/api/runs/" + uid).json()["state"]["organizations"]


def test_dashboard_rejects_provider_aliases():
    with pytest.raises(RuntimeError, match="native"):
        server.guard_models(
            server.BASE.model_copy(update={"assignments": {"a001": "provider:alias"}})
        )


@pytest.mark.skipif(not os.getenv("TEST_DATABASE_URL"), reason="PostgreSQL required")
def test_smallville_overrides(client, monkeypatch):
    monkeypatch.setattr(trials, "DSN", os.environ["TEST_DATABASE_URL"])
    monkeypatch.setattr(
        server,
        "settings",
        lambda: {
            "default_model": "local",
            "assignments": {"a025": "second", "a026": "third"},
        },
    )
    uid = client.post(
        "/api/trials",
        json={
            **payload,
            "template": "smallville",
            "population": 25,
            "institutions": True,
        },
    ).json()["id"]
    with trials.Store(trials.DSN, readonly=True) as db:
        assert db.load(uid)[0]["experiment"]["assignments"] == {"a025": "second"}


def test_spectator_previews_only_accepted_turns_and_clears_on_exit(client):
    run = str(uuid4())
    path = f"/api/runs/{run}/turns"
    with trials.spectator(run) as publish:
        publish({"outcome": "invalid_recipient"})
        assert client.get(path).json() == []
        turn = {
            "tick": 1,
            "actor": "a001",
            "location": "beach",
            "outcome": "accepted",
            "proposal": {
                "action": "say",
                "message": "Hi",
                "target": "a002",
                "summary": "private",
            },
            "response_json": "private",
        }
        publish(turn)
        assert client.get(f"/api/runs/{uuid4()}/turns").json() == []
        response = client.get(path)
        assert "private" not in response.text
        assert response.json()[0]["proposal"]["message"] == "Hi"
        publish({**turn, "tick": 2})
        assert [event["tick"] for event in client.get(path).json()] == [2]
    assert client.get(path).json() == []


def test_spectator_streams_before_next_inference_without_changing_results(client):
    run = str(uuid4())
    path = f"/api/runs/{run}/turns"
    config = trials.TEMPLATES["island"].model_copy(update={"population": 2})
    world = trials.island(config)
    reply = ('{"action":"rest","summary":"Wait"}', {})
    expected = trials.advance(world, config, Mock(decide=Mock(return_value=reply)))
    observed = []

    def decide(*args):
        observed.append(client.get(path).json())
        return reply

    with trials.spectator(run) as publish:
        result = trials.advance(world, config, Mock(decide=decide), publish)
        assert result == expected
        assert observed[0] == []
        assert observed[1][0]["actor"] == result[1][0]["actor"]
        assert len(client.get(path).json()) == 2
    assert client.get(path).json() == []
