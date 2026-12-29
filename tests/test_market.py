from collections import Counter
from pathlib import Path

import pytest
from pydantic import ValidationError

from genesis import market
from genesis.engine import Proposal, apply
from genesis.world import Experiment, World, island, perceive

A, B, C = "a001", "a002", "a003"


@pytest.fixture
def world():
    config = Experiment.model_validate_json(Path("experiments/island.json").read_text())
    config.population = 3
    config.institutions = True
    state = island(config)
    for agent in state.agents.values():
        agent.location = "forest"
        agent.inventory["wood"] = 1
    state.tick = 3
    return state


def balance(world):
    total = Counter()
    for agent in world.agents.values():
        total.update(agent.inventory)
    for site in world.sites.values():
        total.update(site.stock)
    total.update(c.escrow for c in world.contracts.values())
    return total


def act(world, actor, name, target=None):
    before = balance(world)
    args = {"resource": "food", "requested": "wood"} if name in market.POSTINGS else {}
    proposal = Proposal(action=name, target=target, summary="private note", **args)
    prior = world.model_copy(deep=True)
    outcome = apply(world, actor, proposal)
    if outcome != "accepted":
        assert prior == world
    assert balance(world) == before
    return outcome


def test_reserved_wage_and_finite_harvest(world):
    assert act(world, A, "post_job") == "accepted"
    assert world.agents[A].inventory["food"] == 1
    assert act(world, A, "list_goods") == "order_pending"
    assert act(world, A, "work", A) != "accepted"
    assert act(world, B, "buy", A) != "accepted"
    world.agents[A].location = "spring"
    world.sites["forest"].stock["wood"] = 0
    assert act(world, B, "work", A) == "unavailable"
    world.sites["forest"].stock["wood"] = 1
    assert act(world, B, "work", A) == "accepted"
    assert world.agents[A].inventory["wood"] == 2
    assert world.agents[B].inventory["food"] == 3
    assert world.sites["forest"].stock["wood"] == 0
    assert act(world, C, "work", A) == "no_local_order"
    assert "private note" not in str(world.agents[A].memories)


def test_offer_locality_and_atomic_purchase(world):
    assert act(world, A, "list_goods") == "accepted"
    world.agents[C].location = "spring"
    assert not market.view(world, C)
    assert act(world, C, "buy", A) == "no_local_order"
    world.agents[B].inventory["wood"] = 0
    assert act(world, B, "buy", A) == "insufficient_inventory"
    world.agents[B].inventory["wood"] = 1
    assert act(world, B, "buy", A) == "accepted"
    assert world.agents[B].inventory["wood"] == 0
    assert world.agents[A].inventory["wood"] == 2
    assert act(world, B, "buy", A) == "no_local_order"


def test_matured_loan_is_private_and_cannot_be_cancelled(world):
    assert act(world, A, "lend") == "accepted"
    assert act(world, B, "borrow", A) == "accepted"
    assert world.contracts[A].escrow == "wood"
    assert not market.view(world, C)
    assert act(world, C, "repay", A) == "no_local_order"
    assert act(world, A, "cancel") == "active_loan"
    assert act(world, C, "lend") == "accepted"
    assert act(world, B, "borrow", C) == "existing_loan"
    world.agents[B].location = "spring"
    assert market.view(world, B)[0]["issuer"] == A
    assert act(world, B, "repay", A) == "no_local_order"
    world.agents[B].location = "forest"
    world.agents[B].inventory["food"] = 0
    assert act(world, B, "repay", A) == "insufficient_inventory"
    world.agents[B].inventory["food"] = 1
    assert act(world, B, "repay", A) == "accepted"
    assert world.agents[B].inventory["wood"] == 1
    assert world.agents[A].inventory["food"] == 2


def test_expire_and_default_only_once_after_restore(world):
    before = balance(world)
    assert act(world, A, "lend") == "accepted"
    assert act(world, C, "list_goods") == "accepted"
    world.tick += market.ORDER_HOURS - 1
    assert act(world, B, "borrow", A) == "accepted"
    world.tick += 1
    assert act(world, B, "buy", C) == "no_local_order"
    assert market.expire(world)[0]["proposal"]["action"] == "expire"
    assert world.agents[C].inventory["food"] == 2
    restored = World.model_validate_json(world.model_dump_json())
    restored.tick = restored.contracts[A].expires
    assert act(restored, B, "repay", A) == "no_local_order"
    (event,) = market.expire(restored)
    assert event["source"] == "market" and event["proposal"]["action"] == "default"
    assert event["proposal"]["target"] == B
    assert restored.agents[A].inventory["wood"] == 2
    assert restored.agents[B].inventory["wood"] == 0
    assert balance(restored) == before
    assert market.expire(restored) == []


def test_visibility_and_eligibility(world):
    assert act(world, A, "lend") == "accepted"
    assert ("cancel", {}) in market.choices(perceive(world, A))
    assert ("borrow", {"target": [A]}) in market.choices(perceive(world, B))
    assert act(world, A, "cancel") == "accepted"
    assert world.agents[A].inventory["food"] == 2
    world.agents[B].age = 17
    assert not market.choices(perceive(world, B))
    assert act(world, B, "lend") == "adult_required"
    world.institutions = False
    assert not market.choices(perceive(world, A))
    assert act(world, A, "post_job") == "disabled"


def test_impossible_escrow_state():
    with pytest.raises(ValidationError):
        market.Contract(
            kind="sale",
            location="forest",
            resource="wood",
            requested="water",
            posted_at=1,
            expires=49,
            borrower=B,
        )


def test_available_actions_preserve_balances_through_repeated_checkpoints(world):
    from random import Random

    rng = Random(42)
    initial = balance(world)
    for _ in range(80):
        world.tick += 1
        market.expire(world)
        for actor in sorted(world.agents):
            visible = market.choices(perceive(world, actor))
            assert all(all(fields.values()) for _, fields in visible)
            if not visible:
                continue
            option, fields = rng.choice(visible)
            proposal = Proposal(
                action=option,
                summary="Local decision",
                **{k: rng.choice(values) for k, values in fields.items()},
            )
            assert apply(world, actor, proposal) == "accepted"
            assert balance(world) == initial
        world = World.model_validate_json(world.model_dump_json())


def test_expiry_occurs_on_non_decision_hours(world):
    from genesis.engine import advance

    class NoInference:
        def decide(self, *args):
            raise AssertionError("Expiry itself must not invoke inference")

    cfg = Experiment.model_validate_json(Path("experiments/island.json").read_text())
    cfg.institutions = True
    cfg.react_to_messages = False
    cfg.decision_interval = 4
    assert act(world, A, "lend") == "accepted"
    world.tick += market.ORDER_HOURS - 1
    after, events = advance(world, cfg, NoInference())
    assert len(events) == 1 and events[0]["source"] == "market"
    assert not after.contracts and after.tokens == world.tokens
    assert balance(world) == balance(after)
