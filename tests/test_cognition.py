import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from genesis.engine import advance, exhausted
from genesis.world import Experiment, World, island, perceive


class Script:
    def __init__(self, actions):
        self.actions = actions
        self.views = {}

    def decide(self, context, schema):
        key = (context["hour"], context["id"])
        self.views[key] = context
        action = self.actions.get(key, {"action": "rest"})
        return json.dumps({"summary": "Private summary", **action}), {
            "input_tokens": 150,
            "output_tokens": 20,
        }


@pytest.fixture
def config():
    data = json.loads(Path("experiments/island.json").read_text())
    return Experiment.model_validate(
        {
            **data,
            "population": 3,
            "decision_interval": 1,
            "reflection_interval": 2,
            "profiles": {"a001": {"traits": {"trust": 0.1}, "goal": "Acquire water"}},
        }
    )


def test_encounter_to_exchange(config):
    world = island(config)
    a, b, c = world.agents.values()
    a.location = "forest"
    b.location = c.location = "beach"
    assert a.traits["trust"] == 0.1
    actor = Script(
        {
            (1, "a001"): {"action": "move", "target": "beach"},
            (2, "a001"): {
                "action": "say",
                "target": "a002",
                "message": "I need water",
                "attitude": "warm",
                "plan": "Offer food",
                "reflection": "Bea is nearby",
                "goal": "Exchange supplies",
            },
            (3, "a001"): {
                "action": "offer",
                "target": "a002",
                "resource": "food",
                "requested": "water",
            },
            (4, "a002"): {"action": "accept", "target": "a001"},
        }
    )
    for _ in range(4):
        world, events = advance(
            World.model_validate_json(world.model_dump_json()), config, actor
        )
        assert all(e["outcome"] == "accepted" for e in events)
    a, b, c = world.agents.values()
    assert a.goal == "Exchange supplies" and a.reflections == ["Bea is nearby"]
    assert "Offer food" in str(actor.views[3, "a001"])
    assert "I need water" in str(actor.views[4, "a002"]["recall"])
    assert "Offer food" not in str(actor.views[4, "a002"])
    assert "I need water" not in str(actor.views[4, "a003"])
    assert a.inventory["food"] == 1 and b.inventory["water"] == 1
    assert a.inventory["water"] == 3 and b.inventory["food"] == 3
    assert not c.bonds and a.bonds["a002"].trust > b.bonds["a001"].trust
    assert b.memory.episodes[-1].requested == "water"


def test_routine_is_revalidated(config):
    config.population = 1
    config.reflection_interval = 4
    world = island(config)
    world.agents["a001"].location = "spring"
    world.sites["spring"].stock["water"] = 1
    actor = Script(
        {(1, "a001"): {"action": "gather", "resource": "water", "repeat": True}}
    )
    world, _ = advance(world, config, actor)
    world, events = advance(world, config, actor)
    assert events[0]["source"] == "routine" and events[0]["outcome"] == "unavailable"
    assert (
        len(actor.views) == 1
        and world.tokens == 170
        and not world.agents["a001"].routine
    )


def test_event_wakeup_and_limits(config):
    config.decision_interval = 6
    world = island(config)
    world.agents["a001"].notified = True
    world.tick = 1
    config.max_tokens = 4096
    world, events = advance(world, config, Script({}))
    assert [e["actor"] for e in events] == ["a001"]
    assert events[0]["trigger"] == "interaction" and exhausted(world, config)
    with pytest.raises(ValueError):
        advance(world, config, Script({}))


def test_profile_validation(config):
    with pytest.raises(ValidationError):
        Experiment.model_validate(
            {**config.model_dump(), "profiles": {"a003": {"traits": {"trust": 2}}}}
        )
    with pytest.raises(ValidationError):
        Experiment.model_validate(
            {**config.model_dump(), "profiles": {"a010": {"goal": "Hi"}}}
        )


def test_disjoint_context(config):
    world = island(config)
    a = world.agents["a001"]
    a.remember({"tick": 1, "outcome": "accepted", "proposal": {"action": "rest"}})
    context = perceive(world, "a001")
    context["self"]["recent"][0]["proposal"]["action"] = "give"
    assert a.memories[0]["proposal"]["action"] == "rest"


def test_voluntary_charter_log_and_control(config):
    config.storehouses = True
    control = config.model_copy(update={"storehouses": False})
    experiment = island(config)
    for person in experiment.agents.values():
        person.location = "forest"
        person.inventory["wood"] = 2
    actions = Script(
        {
            (1, "a001"): {"action": "propose"},
            (2, "a002"): {"action": "join"},
            (3, "a001"): {"action": "deposit", "resource": "water"},
            (4, "a003"): {"action": "withdraw", "resource": "water"},
            (5, "a002"): {"action": "withdraw", "resource": "water"},
        }
    )
    baseline = experiment.model_copy(deep=True)
    baseline.storehouses = False
    baseline, events = advance(baseline, control, actions)
    assert "storehouse" not in actions.views[1, "a001"]
    assert not baseline.commons and any(e["outcome"] == "disabled" for e in events)
    changes = []
    for _ in range(5):
        experiment, events = advance(experiment, config, actions)
        changes.extend(e for e in events if "institution_before" in e)
    assert [e["proposal"]["action"] for e in changes] == [
        "propose",
        "join",
        "deposit",
        "withdraw",
        "withdraw",
    ]
    assert changes[0]["institution_after"]["built_at"] is None
    assert changes[1]["institution_after"]["built_at"] == 2
    assert changes[3]["outcome"] != "accepted"
    assert changes[3]["institution_before"] == changes[3]["institution_after"]
    assert experiment.agents["a002"].inventory["water"] == 3
    assert sum(a.inventory["wood"] for a in experiment.agents.values()) == 3


def test_recorded_failures_and_raw_text(config):
    from genesis.gateway import GatewayError
    from genesis.replay import Recorded

    class Mixed:
        def decide(self, context, schema):
            if context["id"] == "a001":
                raise GatewayError("offline", 2, 19)
            if context["id"] == "a002":
                return "malformed", {}
            return ' { "action": "rest", "summary": "Wait" } ', {}

    for config.record_responses in (False, True):
        world = island(config)
        state, events = advance(world, config, Mixed())
        assert advance(world, config, Recorded(events)) == (state, events)
        with pytest.raises(RuntimeError):
            advance(world, config, Recorded(list(reversed(events))))
