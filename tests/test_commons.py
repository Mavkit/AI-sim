from collections import Counter
from pathlib import Path

import pytest
from pydantic import ValidationError

from genesis.commons import CHARTER_HOURS, Storehouse, view
from genesis.engine import Proposal, apply, take_turn
from genesis.world import Experiment, World, island, perceive

A, B, C = "a001", "a002", "a003"
SITE = "forest"


@pytest.fixture
def config():
    return Experiment.model_validate_json(
        Path("experiments/island.json").read_text()
    ).model_copy(update={"population": 3, "storehouses": True})


@pytest.fixture
def world(config):
    state = island(config)
    state.tick = 7
    for agent in state.agents.values():
        agent.location = SITE
    state.agents[A].inventory["wood"] = 2
    state.agents[B].inventory["wood"] = 1
    return state


def balances(world: World) -> Counter:
    total = Counter()
    for a in world.agents.values():
        total.update(a.inventory)
    for house in world.commons.values():
        total.update(house.materials)
        total.update(house.stock)
    return total


def act(world, actor, action, resource=None):
    before = balances(world)
    result = apply(
        world,
        actor,
        Proposal(action=action, summary="Local decision", resource=resource),
    )
    assert balances(world) == before
    return result


def build(world):
    assert act(world, A, "propose") == "accepted"
    assert act(world, B, "join") == "accepted"


def test_consent_and_audit_after_checkpoint(world, config):
    class Provider:
        def __init__(self, action):
            self.action = action

        def decide(self, context, schema):
            assert self.action in context["storehouse"]["actions"]
            return Proposal(
                action=self.action, summary="my private note"
            ).model_dump_json(exclude_none=True), {}

    assert not world.commons
    event = take_turn(world, config, A, Provider("propose"))
    assert event["institution_before"] is None
    assert event["institution_after"]["built_at"] is None
    assert world.agents[A].inventory["wood"] == 2
    assert not world.commons[SITE].members
    restored = World.model_validate_json(world.model_dump_json())
    restored.tick += CHARTER_HOURS - 1
    ratified = take_turn(restored, config, B, Provider("join"))
    assert ratified["institution_before"] == event["institution_after"]
    assert ratified["institution_after"]["members"] == [A, B]
    assert ratified["institution_after"]["materials"] == {"wood": 3}
    assert (
        restored.agents[A].inventory["wood"]
        == restored.agents[B].inventory["wood"]
        == 0
    )
    assert restored.agents[A].memories[-1]["action"] == "join"
    assert "my private note" not in str(perceive(restored, C))
    assert World.model_validate_json(restored.model_dump_json()) == restored


@pytest.mark.parametrize(
    "reason",
    [
        "founder_left",
        "founder_spent",
        "partner_spent",
        "underage",
        "self",
        "expired",
        "supersede",
    ],
)
def test_construction_revalidates_before_debit(world, reason):
    assert act(world, A, "propose") == "accepted"
    if reason == "founder_left":
        world.agents[A].location = "spring"
    elif reason == "founder_spent":
        before = view(world, B)
        world.agents[A].inventory["wood"] = 1
        assert view(world, B) == before
    elif reason == "partner_spent":
        world.agents[B].inventory["wood"] = 0
    elif reason == "underage":
        world.agents[B].age = 17
    elif reason == "expired":
        world.tick += CHARTER_HOURS
        assert view(world, B)["status"] == "none"
    untouched = world.model_copy(deep=True)
    assert (
        act(
            world,
            A if reason == "self" else B,
            "propose" if reason == "supersede" else "join",
        )
        != "accepted"
    )
    assert world == untouched


def test_proposals_cancel_or_expire_without_payment(world):
    assert act(world, C, "propose") == "insufficient_inventory"
    assert act(world, A, "propose") == "accepted"
    assert act(world, C, "exit") != "accepted"
    assert act(world, A, "deposit", "food") != "accepted"
    assert act(world, A, "exit") == "accepted"
    assert not world.commons
    assert act(world, A, "propose") == "accepted"
    world.tick += CHARTER_HOURS
    assert act(world, A, "propose") == "accepted"
    assert world.commons[SITE].proposed_at == world.tick
    assert world.agents[A].inventory["wood"] == 2


def test_ownership_is_local_consent_based_and_fully_reversible(world):
    initial = balances(world)
    build(world)
    assert act(world, A, "join") == "already_member"
    assert act(world, A, "deposit", "wood") == "insufficient_inventory"
    assert act(world, A, "deposit", "water") == "accepted"
    assert act(world, C, "withdraw", "water") == "membership_required"
    assert act(world, C, "deposit", "food") == "membership_required"
    assert view(world, C)["actions"] == ["join"]
    assert act(world, C, "join") == "accepted"
    assert view(world, C)["member"]
    assert act(world, C, "withdraw", "water") == "accepted"
    assert act(world, B, "withdraw", "water") == "empty_stock"
    assert act(world, A, "deposit", "food") == "accepted"
    projection = view(world, C)
    projection["stock"]["food"] = 999
    projection["materials"]["wood"] = 0
    assert world.commons[SITE].stock["food"] == 1
    world.agents[C].location = "spring"
    assert view(world, C)["status"] == "none"
    assert act(world, C, "withdraw", "food") == "no_local_charter"
    assert act(world, A, "exit") == "accepted"
    assert act(world, B, "exit") == "accepted"
    assert act(world, A, "withdraw", "food") == "membership_required"
    world.agents[C].location = SITE
    assert "exit" not in view(world, C)["actions"]
    assert act(world, C, "exit") == "stock_remaining"
    assert act(world, C, "withdraw", "food") == "accepted"
    assert act(world, C, "exit") == "accepted"
    assert not world.commons
    assert world.agents[C].inventory["wood"] == 3
    assert balances(world) == initial


def test_disabled_rules_cannot_be_bypassed(world):
    world.storehouses = False
    assert "storehouse" not in perceive(world, A)
    assert act(world, A, "propose") == "disabled"
    assert not world.commons


@pytest.mark.parametrize(
    "invalid",
    [
        {"members": [A]},
        {"built_at": 0, "members": [A, A], "materials": {"wood": 3}},
        {"built_at": 0, "members": [], "materials": {"wood": 3}},
        {"stock": {"water": 0, "food": 1, "wood": 0}},
    ],
)
def test_checkpoint_storehouse_invariants(invalid):
    with pytest.raises(ValidationError):
        Storehouse(founder=A, proposed_at=0, **invalid)
