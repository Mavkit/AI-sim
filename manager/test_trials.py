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
