import json
from pathlib import Path

import pytest

from genesis.engine import advance
from genesis.gateway import GatewayError
from genesis.world import Experiment, World, island, perceive


class Mock:
    def __init__(self, **action):
        self.action = {"summary": "Testing", **action}

    def decide(self, context, schema):
        return json.dumps(self.action), {}


@pytest.fixture
def config():
    return Experiment.model_validate_json(Path("experiments/island.json").read_text())


def test_seed_limits_and_recovery(config):
    world = island(config)
    assert len(world.agents) == 20
    assert world == island(config)
    assert all(not a.contacts and a.age >= 18 for a in world.agents.values())
    config.max_decisions = 21
    provider = Mock(action="rest")
    after, events = advance(world, config, provider)
    assert len(events) == 20 and world.tick == 0
    assert (after, events) == advance(world, config, provider)
    for _ in range(3):
        after, events = advance(after, config, provider)
        assert not events
    restored = World.model_validate_json(after.model_dump_json())
    final, events = advance(restored, config, provider)
    assert len(events) == 1 and final.tick == 5
    with pytest.raises(ValueError):
        advance(final, config, provider)


def test_contested_stock(config):
    world = island(config)
    for a in world.agents.values():
        a.location = "spring"
    world.sites["spring"].stock["water"] = 1
    after, events = advance(world, config, Mock(action="gather", resource="water"))
    assert sum(e["outcome"] == "accepted" for e in events) == 1
    assert after.sites["spring"].stock["water"] == 0
    assert sum(a.inventory["water"] for a in after.agents.values()) == 41


@pytest.mark.parametrize(
    "action",
    [
        {"action": "give", "resource": "food", "target": "a001"},
        {"action": "say", "target": "a002", "message": "secret"},
        {"action": "move", "target": "fields"},
        {"action": "gather", "resource": "gold"},
        {"action": "rest", "actor": "a002"},
        {"action": "consume", "resource": "wood"},
        {"action": "rest", "summary": "x\0"},
    ],
)
def test_rejections(config, action):
    config.population = 2
    world = island(config)
    world.agents["a001"].location = "beach"
    world.agents["a002"].location = "forest"
    after, events = advance(world, config, Mock(**action))
    result = next(e for e in events if e["actor"] == "a001")
    assert result["outcome"] != "accepted"
    assert after.agents["a001"].inventory == world.agents["a001"].inventory
    assert after.agents["a001"].location == "beach"


def test_privacy_and_transfer(config):
    config.population = 2
    config.decision_interval = 1
    world = island(config)
    a, b = world.agents.values()
    a.location = b.location = "spring"
    a.remember({"private": "unseen"})
    assert "unseen" not in str(perceive(world, "a002"))
    after, _ = advance(
        world, config, Mock(action="give", target="a002", resource="food")
    )
    a, b = after.agents.values()
    assert (a.inventory["food"], b.inventory["food"]) == (1, 3)
    assert b.contacts == {"a001": 1}
    for _ in range(10):
        after, _ = advance(
            after, config, Mock(action="say", target="a002", message="hello")
        )
    assert len(after.agents["a002"].memories) == 6
    assert "hello" in str(after.agents["a002"].memories)


def test_gateway_failure(config):
    class Offline:
        def decide(self, *args):
            raise GatewayError("offline")

    after, events = advance(island(config), config, Offline())
    assert len(events) == after.decisions == 20
    assert all(e["outcome"] == "provider_error" for e in events)
