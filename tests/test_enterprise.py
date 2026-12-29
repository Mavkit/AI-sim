from collections import Counter
from pathlib import Path

import pytest

from genesis import enterprise
from genesis.engine import Proposal, apply
from genesis.world import Experiment, World, island, perceive

A, B, C = "a001", "a002", "a003"


def holdings(world):
    units = Counter()
    for site in world.sites.values():
        units.update(site.stock)
    for agent in world.agents.values():
        units.update(agent.inventory)
    for org in world.organizations.values():
        units.update(org.treasury)
    units.update(order.resource for order in world.orders.values())
    return units


def act(world, actor, action, **kwargs):
    if action != "found":
        kwargs["organization"] = A
    initial = holdings(world)
    result = apply(
        world, actor, Proposal(action=action, summary="Enterprise decision", **kwargs)
    )
    assert holdings(world) == initial
    return result


def elect(world, actor):
    assert act(world, A, "motion", rule="elect", target=actor) == "accepted"
    for voter in (A, B):
        assert act(world, voter, "support") == "accepted"


@pytest.fixture
def world():
    config = Experiment.model_validate_json(Path("experiments/island.json").read_text())
    config.institutions = True
    config.population = 3
    state = island(config)
    state.tick = 5
    for agent in state.agents.values():
        agent.location = "forest"
    assert (
        act(state, A, "found", title="Timber yard", kind="enterprise", rule="majority")
        == "accepted"
    )
    assert act(state, B, "enlist") == "accepted"
    elect(state, B)
    assert act(state, A, "contribute", resource="food") == "accepted"
    return state


def hire(world):
    return act(world, B, "hire", resource="food", requested="wood")


def vend(world):
    return act(world, B, "vend", resource="food", requested="water")


def test_hire_harvests_from_site_and_pays_once(world):
    stock = world.sites["forest"].stock["wood"]
    assert hire(world) == "accepted"
    assert vend(world) == "order_pending"
    assert world.organizations[A].treasury["food"] == 0
    restored = World.model_validate_json(world.model_dump_json())
    assert act(restored, B, "fulfill") == "self_fulfillment"
    assert act(restored, C, "fulfill") == "accepted"
    assert restored.agents[C].inventory["food"] == 3
    assert restored.organizations[A].treasury["wood"] == 1
    assert restored.sites["forest"].stock["wood"] == stock - 1
    assert act(restored, A, "fulfill") == "no_local_order"


def test_vend_accepts_only_private_inventory_and_credits_treasury(world):
    before = world.agents[B].inventory.copy()
    assert vend(world) == "accepted"
    assert act(world, C, "fulfill") == "accepted"
    assert world.agents[C].inventory == {"food": 3, "water": 1, "wood": 0}
    assert world.organizations[A].treasury["water"] == 1
    assert world.agents[B].inventory == before


@pytest.mark.parametrize(
    "reason", ["missing_stock", "no_inventory", "remote", "minor", "expired"]
)
def test_rejected_fulfillment_preserves_escrow(world, reason):
    if reason == "missing_stock":
        assert hire(world) == "accepted"
        world.sites["forest"].stock["wood"] = 0
    else:
        assert vend(world) == "accepted"
        if reason == "no_inventory":
            world.agents[C].inventory["water"] = 0
        elif reason == "remote":
            world.agents[C].location = "spring"
            assert not enterprise.view(world, C)
        elif reason == "minor":
            world.agents[C].age = 17
        elif reason == "expired":
            world.tick += 24
    before = world.model_copy(deep=True)
    assert act(world, C, "fulfill") != "accepted"
    assert world == before


def test_no_unilateral_post_or_spending_an_earmark(world):
    assert act(world, A, "hire", resource="food", requested="wood") == "unauthorized"
    assert (
        act(world, B, "hire", resource="food", requested="food")
        == "identical_resources"
    )
    assert (
        act(world, A, "motion", rule="grant", resource="food", target=B) == "accepted"
    )
    assert hire(world) == "insufficient_free_funds"
    for voter in (A, B):
        assert act(world, voter, "support") == "accepted"
    assert vend(world) == "insufficient_free_funds"
    assert act(world, A, "contribute", resource="food") == "accepted"
    assert vend(world) == "accepted"
    assert act(world, A, "disburse", resource="food", target=B) == "accepted"


def test_retraction_follows_office_and_returns_asset_to_organization(world):
    assert hire(world) == "accepted"
    elect(world, A)
    assert act(world, B, "retract") == "unauthorized"
    assert act(world, A, "retract") == "accepted"
    assert world.organizations[A].treasury["food"] == 1
    assert not world.orders


def test_expiration_preserves_owner_and_releases_escrow_once(world):
    assert vend(world) == "accepted"
    assert act(world, B, "resign") == "accepted"
    assert act(world, A, "resign") != "accepted"
    initial = holdings(world)
    world.tick += 23
    assert not enterprise.expire(world)
    world.tick += 1
    (event,) = enterprise.expire(world)
    assert event["proposal"]["organization"] == A
    assert event["source"] == "enterprise"
    assert event["order_before"]["author"] == B and event["order_after"] is None
    assert event["organization_before"]["treasury"]["food"] == 0
    assert event["organization_after"]["treasury"]["food"] == 1
    assert not enterprise.expire(world)
    assert holdings(world) == initial


def test_order_visibility_and_eligibility(world):
    def options(actor):
        return {action for action, _ in enterprise.choices(perceive(world, actor))}

    assert options(B) == {"hire", "vend"}
    assert not options(A)
    assert hire(world) == "accepted"
    assert options(B) == {"retract"}
    assert options(C) == {"fulfill"}
    world.organizations[A].kind = "club"
    assert act(world, C, "fulfill") == "no_local_enterprise"


def test_enterprise_roundtrip_and_receipts(world):
    import json

    from genesis.engine import advance
    from genesis.replay import Recorded
    from genesis.report import metrics

    cfg = Experiment.model_validate_json(Path("experiments/island.json").read_text())
    cfg.decision_interval = 1
    cfg.institutions = True

    class Orders:
        def decide(self, context, schema):
            action = {
                (6, B): {
                    "action": "hire",
                    "organization": A,
                    "resource": "food",
                    "requested": "wood",
                },
                (7, C): {"action": "fulfill", "organization": A},
            }.get((context["hour"], context["id"]), {"action": "rest"})
            assert action["action"] in [
                v["properties"]["action"]["enum"][0] for v in schema["anyOf"]
            ]
            return json.dumps({"summary": "Order", **action}), {}

    history = []
    for _ in range(2):
        result, events = advance(world, cfg, Orders())
        assert all(e["outcome"] == "accepted" for e in events)
        assert advance(world, cfg, Recorded(events)) == (result, events)
        history.extend(events)
        assert holdings(world) == holdings(result)
        world = result
    assert metrics(world.model_dump(), history)["jobs"] == 1
    assert world.organizations[A].treasury["wood"] == 1
