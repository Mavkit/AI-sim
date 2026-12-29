from pathlib import Path

import pytest

from genesis.engine import Proposal, apply
from genesis.social import OFFER_HOURS, VIEW_LIMIT, relationship, view
from genesis.world import Experiment, World, island, perceive

A, B, C = "a001", "a002", "a003"


@pytest.fixture
def world():
    config = Experiment.model_validate_json(Path("experiments/island.json").read_text())
    state = island(config)
    state.tick = 1
    for agent in state.agents.values():
        agent.location = "spring"
    return state


def act(world, actor, target, action, **arguments):
    proposal = Proposal(
        action=action, target=target, summary="private appraisal", **arguments
    )
    return apply(world, actor, proposal)


def offer(world, target=B):
    return act(world, A, target, "offer", resource="food", requested="water")


def test_private_conversations_and_reciprocal_appraisals(world):
    a, b, c = (world.agents[key] for key in (A, B, C))
    assert not a.bonds and not b.bonds
    for _ in range(5):
        assert (
            act(world, A, B, "say", message="Meet at the spring", attitude="warm")
            == "accepted"
        )
    assert a.bonds[B].trust > 0 and a.bonds[B].affinity > 0
    assert b.bonds[A].trust == b.bonds[A].affinity == 0
    assert not c.bonds
    assert b.memories[-1] == {
        "hour": 1,
        "location": "spring",
        "action": "say",
        "message": "Meet at the spring",
        "from": A,
    }
    assert "Meet at the spring" not in str(perceive(world, C))
    assert "private appraisal" not in str(perceive(world, B))
    assert relationship(world, A, B) is None
    for _ in range(5):
        act(world, B, A, "say", message="I will", attitude="warm")
    assert relationship(world, A, B) == relationship(world, B, A) == "friendship"
    for _ in range(40):
        for source, target in [(A, B), (B, A)]:
            act(world, source, target, "say", message="I disagree", attitude="cold")
    assert relationship(world, A, B) == "rivalry"
    assert a.bonds[B].trust == b.bonds[A].affinity == -100


def test_neutral_talk_and_decline_do_not_imply_friendship_or_conflict(world):
    for _ in range(12):
        act(world, A, B, "say", message="Water?")
    assert offer(world) == "accepted"
    assert act(world, B, A, "decline") == "accepted"
    assert relationship(world, A, B) is None
    assert world.agents[B].bonds[A].trust == 0
    assert world.agents[A].inventory == world.agents[B].inventory
    assert act(world, B, A, "accept") == "no_active_offer"


def test_acceptance_conserves_inventory_across_resume_and_cannot_repeat(world):
    assert offer(world) == "accepted"
    assert world.agents[A].inventory["food"] == 2
    assert view(world.agents[B], [A], 1)["offers"][A] == {
        "resource": "food",
        "requested": "water",
        "expires": 1 + OFFER_HOURS,
    }
    assert not view(world.agents[B], [C], 1)["offers"]
    restored = World.model_validate_json(world.model_dump_json())
    assert act(restored, B, A, "accept") == "accepted"
    a, b = restored.agents[A], restored.agents[B]
    assert a.inventory == {"food": 1, "water": 3, "wood": 0}
    assert b.inventory == {"food": 3, "water": 1, "wood": 0}
    assert a.bonds[B].trust == b.bonds[A].trust > 0
    assert not b.offers
    settled = restored.model_copy(deep=True)
    assert act(restored, B, A, "accept") == "no_active_offer"
    assert restored == settled


@pytest.mark.parametrize(
    "fault", ["overdraw", "no_payment", "third_party", "left", "expired", "replacement"]
)
def test_rejected_trades_leave_state_intact(world, fault):
    assert offer(world) == "accepted"
    if fault == "overdraw":
        world.agents[A].inventory["food"] = 0
    if fault == "no_payment":
        world.agents[B].inventory["water"] = 0
    if fault == "left":
        world.agents[B].location = "beach"
    if fault == "expired":
        world.tick += OFFER_HOURS
        assert not view(world.agents[B], [A], world.tick)["offers"]
    before = world.model_copy(deep=True)
    if fault == "replacement":
        result = act(world, A, B, "offer", resource="water", requested="wood")
    else:
        result = act(world, C if fault == "third_party" else B, A, "accept")
    assert result != "accepted"
    assert world == before


def test_multiple_offers_cannot_double_spend(world):
    world.agents[A].inventory["food"] = 1
    assert offer(world, B) == offer(world, C) == "accepted"
    assert act(world, C, A, "accept") == "accepted"
    assert act(world, B, A, "accept") == "trade_unavailable"
    assert offer(world) == "insufficient_inventory"
    assert world.agents[A].inventory["food"] == 0


def test_local_projection_is_bounded_and_deterministic(world):
    peers = sorted(set(world.agents) - {B})
    for actor in reversed(peers):
        act(world, actor, B, "offer", resource="food", requested="water")
    projection = view(world.agents[B], peers, 1)
    assert len(projection["bonds"]) == len(projection["offers"]) == VIEW_LIMIT
    assert projection == view(world.agents[B], list(reversed(peers)), 1)
    assert set(projection["offers"]) == set(projection["bonds"])


def test_gift_and_opinion_change_different_sides_of_a_bond(world):
    assert act(world, A, B, "give", resource="food", attitude="cold") == "accepted"
    a, b = world.agents[A], world.agents[B]
    assert a.bonds[B].trust < 0 < b.bonds[A].trust
    assert a.bonds[B].affinity < 0 < b.bonds[A].affinity
    assert a.inventory["food"] + b.inventory["food"] == 4
    assert view(b, [A], 1)["bonds"][A]["trust"] == 5
    assert not view(b, [C], 1)["bonds"]
    assert "cold" not in str(perceive(world, B))


def test_depleted_payment_can_be_replenished_before_expiry(world):
    assert offer(world) == "accepted"
    world.agents[B].inventory["water"] = 0
    assert act(world, B, A, "accept") == "trade_unavailable"
    assert act(world, C, B, "give", resource="water") == "accepted"
    world.tick += OFFER_HOURS - 1
    assert act(world, B, A, "accept") == "accepted"
    assert world.agents[B].inventory["water"] == 0
    assert world.agents[B].inventory["food"] == 3
