"""No network or live API credentials are used in this suite."""

import json

import httpx
import pytest

from genesis.gateway import GatewayError
from genesis.providers import configured

SCHEMA = {
    "anyOf": [
        {
            "type": "object",
            "properties": {
                "action": {"enum": ["rest"]},
                "summary": {"type": "string", "minLength": 1, "maxLength": 160},
                "plan": {"type": "string", "minLength": 1, "maxLength": 100},
            },
            "required": ["action", "summary"],
            "additionalProperties": False,
        }
    ]
}
LOCAL = {
    "kind": "openai",
    "endpoint": "http://127.0.0.1:8080/v1/chat/completions",
    "model": "local",
}
REMOTE = {
    **LOCAL,
    "endpoint": "https://provider.invalid/v1/chat/completions",
    "key_env": "GENESIS_KEY_TEST",
    "input_micros_per_million": 1000000,
    "output_micros_per_million": 3000000,
}
SECRET = "private-token-for-mock"
ACTION = {"action": "rest", "summary": "wait", "plan": None}
CONTENT = json.dumps({"decision": ACTION})
OPENAI = {
    "choices": [{"finish_reason": "stop", "message": {"content": CONTENT}}],
    "usage": {"prompt_tokens": 12, "completion_tokens": 4},
}
ANTHROPIC = {
    "content": [{"type": "text", "text": CONTENT}],
    "stop_reason": "end_turn",
    "usage": {"input_tokens": 12, "output_tokens": 4},
}


@pytest.fixture
def mock(monkeypatch):
    monkeypatch.delenv("GENESIS_ALLOW_EXTERNAL", raising=False)
    monkeypatch.setenv("GENESIS_KEY_TEST", SECRET)
    real = httpx.Client
    calls = []

    def install(settings=LOCAL, reply=None):
        monkeypatch.setenv("GENESIS_PROVIDERS", json.dumps({"alias": settings}))

        def handler(request):
            calls.append(request)
            if isinstance(reply, Exception):
                raise reply
            return reply or httpx.Response(200, json=OPENAI)

        def factory(**kwargs):
            assert not kwargs["follow_redirects"] and not kwargs["trust_env"]
            return real(transport=httpx.MockTransport(handler), **kwargs)

        monkeypatch.setattr(httpx, "Client", factory)
        return calls

    return install


@pytest.mark.parametrize("kind", ["anthropic", "openai"])
def test_structured_request_and_usage(mock, monkeypatch, kind):
    monkeypatch.setenv("GENESIS_ALLOW_EXTERNAL", "1")
    anthropic = kind == "anthropic"
    config = {**REMOTE, "kind": kind}
    if anthropic:
        config["endpoint"] = "https://provider.invalid/v1/messages"
    calls = mock(config, httpx.Response(200, json=ANTHROPIC if anthropic else OPENAI))
    provider = configured("alias", 3)
    raw, usage = provider.decide({"id": "a001", "private": "hello"}, SCHEMA)
    assert json.loads(raw) == {"action": "rest", "summary": "wait"}
    assert usage["cost_micros"] == 24 < provider.reserve_micros
    assert usage["attempts"] == 1 and usage["latency_ms"] >= 0
    (request,) = calls
    payload = json.loads(request.content)
    assert SECRET not in str(payload) and SECRET not in str(usage)
    assert "tools" not in payload and not payload["stream"]
    if anthropic:
        assert request.headers["x-api-key"] == SECRET
        assert payload["messages"][0]["role"] == "user"
        spec = payload["output_config"]["format"]["schema"]
    else:
        assert request.headers["Authorization"] == "Bearer " + SECRET
        assert payload["messages"][0]["role"] == "system"
        spec = payload["response_format"]["json_schema"]["schema"]
    variant = spec["properties"]["decision"]["anyOf"][0]
    assert "plan" in variant["required"]
    assert "null" in variant["properties"]["plan"]["type"]
    assert "plan" not in SCHEMA["anyOf"][0]["required"]


def test_loopback_and_missing_alias(mock):
    calls = mock()
    with pytest.raises(ValueError):
        configured("unknown", 3)
    provider = configured("alias", 3)
    assert provider.reserve_micros == 0
    assert provider.decide({"id": "a001"}, SCHEMA)[1]["cost_micros"] == 0
    assert "Authorization" not in calls[0].headers


@pytest.mark.parametrize(
    "patch",
    [
        {"endpoint": "http://provider.invalid/v1/chat/completions"},
        {"endpoint": "https://user:secret@provider.invalid/v1/messages"},
        {"endpoint": "https://provider.invalid/?key=secret"},
        {"key_env": "DATABASE_URL"},
        {"key_env": "GENESIS_KEY_MISSING"},
        {"key": "raw-secret"},
        {"input_micros_per_million": 0},
        {"output_micros_per_million": -1},
    ],
)
def test_refuse_unsafe_settings(mock, monkeypatch, patch):
    monkeypatch.setenv("GENESIS_ALLOW_EXTERNAL", "1")
    calls = mock({**REMOTE, **patch})
    with pytest.raises(ValueError) as error:
        configured("alias", 3)
    assert not calls and "secret" not in str(error.value)


def test_revoked_authorization_blocks_request(mock, monkeypatch):
    calls = mock(REMOTE)
    with pytest.raises(ValueError):
        configured("alias", 3)
    monkeypatch.setenv("GENESIS_ALLOW_EXTERNAL", "1")
    provider = configured("alias", 3)
    monkeypatch.delenv("GENESIS_ALLOW_EXTERNAL")
    with pytest.raises(GatewayError) as error:
        provider.decide({"id": "a001"}, SCHEMA)
    assert not calls and error.value.cost_micros == 0


@pytest.mark.parametrize(
    "reply",
    [
        httpx.Response(302, headers={"location": "https://other.invalid"}),
        httpx.Response(401, text=SECRET),
        httpx.Response(200, text="x" * 65537),
        httpx.ReadTimeout(SECRET),
        httpx.Response(200, json={**OPENAI, "usage": {"completion_tokens": -1}}),
        httpx.Response(
            200,
            json={
                "choices": [
                    {
                        "finish_reason": "stop",
                        "message": {"content": CONTENT.replace("rest", "give")},
                    }
                ]
            },
        ),
    ],
)
def test_failure_spends_reserve_once_without_error_leaks(mock, monkeypatch, reply):
    monkeypatch.setenv("GENESIS_ALLOW_EXTERNAL", "1")
    calls = mock(REMOTE, reply)
    provider = configured("alias", 3)
    with pytest.raises(GatewayError) as err:
        provider.decide({"id": "a001"}, SCHEMA)
    assert len(calls) == err.value.attempts == 1
    assert err.value.cost_micros == provider.reserve_micros
    assert SECRET not in str(err.value) and err.value.__context__ is None


def test_unreported_usage_charged_at_reserve(mock, monkeypatch):
    monkeypatch.setenv("GENESIS_ALLOW_EXTERNAL", "1")
    mock(REMOTE, httpx.Response(200, json={**OPENAI, "usage": None}))
    provider = configured("alias", 3)
    _, usage = provider.decide({"id": "a001"}, SCHEMA)
    assert usage["cost_micros"] == provider.reserve_micros
    assert usage["input_tokens"] is None


def test_reject_echoed_credential_in_successful_response(mock, monkeypatch):
    monkeypatch.setenv("GENESIS_ALLOW_EXTERNAL", "1")
    payload = {
        "choices": [
            {
                "finish_reason": "stop",
                "message": {"content": CONTENT.replace("wait", SECRET)},
            }
        ]
    }
    mock(REMOTE, httpx.Response(200, json=payload))
    with pytest.raises(GatewayError) as err:
        configured("alias", 3).decide({"id": "a001"}, SCHEMA)
    assert SECRET not in str(err.value)


def test_oversized_prompt_fails_before_transport(mock):
    calls = mock()
    with pytest.raises(GatewayError) as err:
        configured("alias", 3).decide({"id": "a001", "memory": "a" * 65536}, SCHEMA)
    assert err.value.attempts == 0 and not calls


def provider_config(limit=66112):
    from pathlib import Path

    from genesis.world import Experiment

    data = json.loads(Path("experiments/island.json").read_text())
    return Experiment.model_validate(
        {**data, "model": "provider:alias", "max_cost_micros": limit}
    )


def test_cli_external_authorization_and_token_bound(mock, monkeypatch):
    from genesis.__main__ import LocalModels
    from genesis.engine import exhausted
    from genesis.world import island

    monkeypatch.setenv("GENESIS_ALLOW_EXTERNAL", "1")
    calls = mock(REMOTE)
    with pytest.raises(ValueError, match="allow-external"):
        LocalModels(provider_config())
    for limit in [None, 66111]:
        with pytest.raises(ValueError, match="max_cost_micros"):
            LocalModels(provider_config(limit), allow_external=True)
    config = provider_config()
    config.max_tokens = 65727
    assert exhausted(island(config), config)
    with pytest.raises(RuntimeError, match="durable"):
        LocalModels(config, allow_external=True).decide({"id": "a001"}, SCHEMA)
    assert not calls


@pytest.mark.parametrize("result", ["success", "failure", "interrupted"])
def test_durable_spending_limit(mock, monkeypatch, result):
    import os

    from genesis.__main__ import VERSION, LocalModels
    from genesis.engine import advance, exhausted
    from genesis.replay import verify
    from genesis.store import Store
    from genesis.world import island

    if not (dsn := os.getenv("TEST_DATABASE_URL")):
        pytest.skip("Requires PostgreSQL")
    monkeypatch.setenv("GENESIS_ALLOW_EXTERNAL", "1")
    calls = mock(REMOTE, httpx.Response(503) if result == "failure" else None)
    config = provider_config()
    world = island(config)
    with Store(dsn) as db:
        run = db.create(
            {"experiment": config.model_dump(), "version": VERSION}, world.model_dump()
        )
        if result == "interrupted":
            assert db.reserve(run, 1, 66112)
    with Store(dsn) as db:
        provider = LocalModels(config, allow_external=True)
        provider.ledger = (db, run)
        state, events = advance(world, config, provider)
        assert (
            state.cost_micros
            == {"success": 24, "failure": 66112, "interrupted": 0}[result]
        )
        assert exhausted(state, config) and state.budget_blocked
        assert events[-1]["usage"]["attempts"] == 0
        assert events[-1]["budget_tokens"] == 0
        assert len(calls) == (0 if result == "interrupted" else 1)
        db.commit(run, 1, state.model_dump(), events)
        assert not db.reserve(run, 2, 66112)
        child = db.fork(run, 1)
        if result != "interrupted":
            assert not db.reserve(child, 2, 66112)
        monkeypatch.delenv("GENESIS_PROVIDERS")
        assert verify(db, run, VERSION)["verified_checkpoints"] == 2
        assert SECRET not in str(db.load(run)) + str(events)
