from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient

from genesis import __main__ as cli

from . import server


@pytest.fixture
def client(monkeypatch, tmp_path):
    monkeypatch.setattr(server, "SETTINGS", tmp_path / "settings.json")
    monkeypatch.setattr(server, "job", None)
    monkeypatch.setattr(
        server.native,
        "inventory",
        lambda: {
            "running": True,
            "models": [
                {"name": "small", "digest": "a" * 64, "required": 1, "safe": True}
            ],
            "available": 16 * 1024**3,
        },
    )
    return TestClient(
        server.app, base_url="http://127.0.0.1:8765", headers={"X-Genesis": "1"}
    )


def test_local_only(client, monkeypatch):
    install = Mock()
    monkeypatch.setattr(server.native, "install", install)
    for headers in ({"origin": "https://other.example"}, {"x-genesis": "0"}):
        assert client.post("/api/install", json={}, headers=headers).status_code == 403
    assert (
        client.get("/api/status", headers={"host": "other.example"}).status_code == 400
    )
    install.assert_not_called()


def test_assignment(client):
    assert (
        client.post("/api/assign", json={"name": "small", "agent": "a101"}).status_code
        == 422
    )
    client.post("/api/assign", json={"name": "small", "agent": "a001"})
    assert client.get("/api/status").json()["assignments"] == {"a001": "small"}
    client.post("/api/assign", json={"name": "small"})
    assert server.settings()["assignments"] == {}
    assert server.settings()["default_model"] == "small"
    client.post("/api/assign", json={"name": "absent"})
    assert server.job["error"]
    assert server.settings()["default_model"] == "small"


def test_model_routing(monkeypatch):
    class Provider:
        def __init__(self, name, *args):
            self.name = name

        def decide(self, *args):
            return self.name, {}

    monkeypatch.setattr(cli, "Ollama", Provider)
    config = server.BASE.model_copy(update={"assignments": {"a001": "different"}})
    models = cli.LocalModels(config)
    assert models.decide({"id": "a001"}, {})[0] == "different"
    assert models.decide({"id": "a002"}, {})[0] == config.model


def test_serial_operations(client, monkeypatch):
    with server.lock:
        assert client.post("/api/install", json={}).status_code == 409
    monkeypatch.setattr(
        server.native,
        "pull",
        lambda name, verified_size: iter([{"completed": 30, "total": 30}]),
    )
    monkeypatch.setattr(
        server.imports, "preview", lambda *_: {"size": 30, "digest": "a" * 64}
    )
    client.post("/api/pull", json={"name": "small", "digest": "a" * 64})
    assert server.job["completed"] == 30 and not server.job["busy"]
    monkeypatch.setattr(
        server,
        "benchmark",
        lambda name: {"quality": 0.25, "reliability": 1, "latency_ms": 20},
    )
    client.post("/api/benchmark", json={"name": "small"})
    assert client.get("/api/status").json()["benchmarks"]["small"]["quality"] == 0.25


def test_manager_run(client, monkeypatch):
    import os

    dsn = os.getenv("TEST_DATABASE_URL")
    if not dsn:
        pytest.skip("PostgreSQL required")
    store = server.Store
    monkeypatch.setattr(server, "Store", lambda _: store(dsn))
    monkeypatch.setattr(server.subprocess, "run", Mock())
    monkeypatch.setattr(
        cli.Ollama, "decide", lambda *args: ('{"action":"rest","summary":"Wait"}', {})
    )
    client.post("/api/assign", json={"name": "small"})
    client.post("/api/run", json={})
    assert "20/20 accepted" in server.job["status"], server.job
    with store(dsn) as db:
        run = server.job["status"].split()[1]
        assert db.load(run)[0]["experiment"]["model"] == "small"
        assert all(event["usage"]["model"] == "small" for event in db.events(run))


def test_group_assignment_and_budget(client):
    client.post("/api/budget", json={"disk_limit": 30})
    client.post("/api/assign", json={"name": "small", "agents": ["a001", "a002"]})
    assert server.settings()["assignments"] == {"a001": "small", "a002": "small"}
    assert server.settings()["disk_limit"] == 30
    assert (
        client.post("/api/assign", json={"name": "small", "agents": []}).status_code
        == 422
    )


def test_unconfirmed_revision(client, monkeypatch):
    pull = Mock(side_effect=AssertionError)
    monkeypatch.setattr(server.native, "pull", pull)
    monkeypatch.setattr(
        server.imports, "preview", lambda *_: {"size": 30, "digest": "b" * 64}
    )
    client.post("/api/pull", json={"name": "new:1", "digest": "a" * 64})
    pull.assert_not_called()
    assert "approve" in server.job["error"]


def test_attest_installed_conversion(client, monkeypatch):
    monkeypatch.setattr(server.imports, "installed_digest", lambda name: "b" * 64)
    client.post("/api/verify", json={"name": server.MUNIN, "digest": "a" * 64})
    assert "verified_munin_digest" not in server.settings()
    client.post("/api/verify", json={"name": server.MUNIN, "digest": "b" * 64})
    assert server.settings()["verified_munin_digest"] == "b" * 64


def test_large_population_override(client, monkeypatch):
    status = client.get("/api/status").json()
    assert len(status["agents"]) == 20
    assert status["assignment_slots"][-1] == "a100"
    for agent in ("a001", "a025", "a100"):
        assert client.post(
            "/api/assign", json={"agent": agent, "name": "small"}
        ).is_success
    assert len(server.settings()["assignments"]) == 3
    guard = Mock(side_effect=RuntimeError("Stop before inference"))
    monkeypatch.setattr(server, "guard_models", guard)
    with pytest.raises(RuntimeError, match="Stop before inference"):
        server.run_hour(server.settings())
    assert guard.call_args.args[0].assignments == {"a001": "small"}
