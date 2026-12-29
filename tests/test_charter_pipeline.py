import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from genesis.engine import Proposal, advance
from genesis.replay import Recorded
from genesis.world import Experiment, World, island


def scenario(enabled=True):
    data = json.loads(Path("experiments/island.json").read_text())
    return Experiment.model_validate(
        {
            **data,
            "population": 3,
            "decision_interval": 1,
            "institutions": enabled,
            "sites": {"valley": {"routes": [], "stock": {"food": 40}}},
        }
    )


class Ballot:
    def __init__(self):
        self.choices = {}

    def decide(self, context, schema):
        key = context["hour"], context["id"]
        self.choices[key] = {
            p["properties"]["action"]["enum"][0] for p in schema["anyOf"]
        }
        plans = {
            (1, "a001"): {
                "action": "found",
                "title": "Valley",
                "kind": "council",
                "rule": "unanimity",
            },
            (2, "a002"): {"action": "enlist", "organization": "a001"},
            (3, "a002"): {
                "action": "motion",
                "organization": "a001",
                "rule": "levy",
                "resource": "food",
            },
            (4, "a001"): {"action": "support", "organization": "a001"},
            (5, "a002"): {"action": "support", "organization": "a001"},
            (6, "a001"): {"action": "gather", "resource": "food"},
            (6, "a003"): {"action": "gather", "resource": "food"},
        }
        return json.dumps(
            {"summary": "Trial", **plans.get(key, {"action": "rest"})}
        ), {}


def test_recorded_council():
    config = scenario()
    world = island(config)
    provider = Ballot()
    decisions = {}
    for _ in range(6):
        updated, events = advance(world, config, provider)
        assert all(e["outcome"] == "accepted" for e in events), events
        assert advance(world, config, Recorded(events)) == (updated, events)
        world = World.model_validate_json(updated.model_dump_json())
        for e in events:
            key = e["tick"], e["actor"]
            assert e["proposal"]["action"] in provider.choices[key]
            decisions[key] = e
    assert decisions[1, "a001"]["organization_after"]["ratified_at"] is None
    assert decisions[2, "a002"]["organization_after"]["ratified_at"] == 2
    assert decisions[4, "a001"]["organization_after"]["levy"] is None
    assert decisions[5, "a002"]["organization_after"]["levy"] == "food"
    assert decisions[6, "a001"]["levy"]["organization"] == "a001"
    assert "levy" not in decisions[6, "a003"]
    assert world.organizations["a001"].treasury["food"] == 1
    assert world.agents["a001"].inventory["food"] == 2
    assert world.agents["a003"].inventory["food"] == 3
    assert world.sites["valley"].stock["food"] == 38


def test_disabled_control():
    config = scenario(False)
    provider = Ballot()
    world, events = advance(island(config), config, provider)
    assert not world.organizations and "found" not in provider.choices[1, "a001"]
    assert next(e["outcome"] for e in events if e["actor"] == "a001") == "disabled"


@pytest.mark.parametrize(
    "extra",
    [
        {"rule": "elect"},
        {"rule": "grant", "resource": "food"},
        {"rule": "majority", "resource": "water"},
        {"rule": "levy", "resource": "food", "target": "a002"},
    ],
)
def test_strict_motions(extra):
    with pytest.raises(ValidationError):
        Proposal(action="motion", organization="a001", summary="Attempt", **extra)


def test_governance_database_replay():
    import os

    from genesis.__main__ import VERSION
    from genesis.replay import verify
    from genesis.store import Store

    if not os.getenv("TEST_DATABASE_URL"):
        pytest.skip("PostgreSQL required")
    config = scenario()
    actor = Ballot()
    world = island(config)
    with Store(os.environ["TEST_DATABASE_URL"]) as db:
        uid = db.create(
            {"experiment": config.model_dump(), "version": VERSION}, world.model_dump()
        )
        for _ in range(6):
            world, events = advance(world, config, actor)
            db.commit(uid, world.tick, world.model_dump(), events)
        assert verify(db, uid, VERSION)["decisions"] == 18
        child = db.fork(uid, 4)
        assert verify(db, child, VERSION)["decisions"] == 12
        assert db.load(child)[1]["organizations"]["a001"]["levy"] is None
