from collections import Counter
from pathlib import Path

import pytest

from genesis import governance
from genesis.engine import Proposal, apply
from genesis.world import Experiment, World, island, perceive

A, B, C, D = "a001", "a002", "a003", "a004"


@pytest.fixture
def world():
    config = Experiment.model_validate_json(Path("experiments/island.json").read_text())
    config.institutions = True
    state = island(config)
    state.tick = 3
    for agent in state.agents.values():
        agent.location = "forest"
    return state


def total(world):
    quantities = Counter()
    for obj in world.agents.values():
        quantities.update(obj.inventory)
    for site in world.sites.values():
        quantities.update(site.stock)
    for org in world.organizations.values():
        quantities.update(org.treasury)
    return quantities


def act(world, actor, action, key=A, **kw):
    if action == "found":
        kw.update(title="Forum", kind="club")
    elif action != "gather":
        kw.update(organization=key)
    before = total(world)
    result = apply(world, actor, Proposal(action=action, summary="Decision", **kw))
    assert before == total(world)
    return result


def found(world, rule="majority", owner=A, partner=B):
    assert act(world, owner, "found", rule=rule) == "accepted"
    assert act(world, partner, "enlist", owner) == "accepted"
    return world.organizations[owner]


def pass_motion(world, rule, owner=A, partner=B, **kw):
    assert act(world, owner, "motion", owner, rule=rule, **kw) == "accepted"
    assert act(world, owner, "support", owner) == "accepted"
    assert act(world, partner, "support", owner) == "accepted"


def test_founding_requires_two_local_adults(world):
    assert not world.organizations
    assert act(world, A, "found", rule="majority") == "accepted"
    assert act(world, A, "enlist") != "accepted"
    assert act(world, A, "motion", rule="levy", resource="food") != "accepted"
    world.agents[A].location = "beach"
    assert governance.view(world, A) == []
    assert act(world, B, "enlist") != "accepted"
    world.agents[A].location = "forest"
    world.agents[B].age = 17
    assert act(world, B, "enlist") != "accepted"
    assert act(world, C, "enlist") == "accepted"
    assert world.organizations[A].members == [A, C]


def test_snapshot_votes_and_constitutional_change(world):
    org = found(world)
    assert act(world, C, "enlist") == "accepted"
    assert act(world, A, "motion", rule="unanimity") == "accepted"
    assert org.motion.support == []
    assert act(world, D, "enlist") == "accepted"
    assert act(world, D, "support") == "ineligible_ballot"
    assert act(world, A, "support") == "accepted"
    assert act(world, A, "support") == "ineligible_ballot"
    assert act(world, B, "support") == "accepted"
    assert org.rule == "unanimity" and org.motion is None
    assert act(world, C, "motion", rule="elect", target=C) == "accepted"
    assert act(world, D, "oppose") == "accepted"
    assert org.leader is None and org.motion is None
    assert act(world, A, "motion", rule="levy", resource="water") == "accepted"
    assert act(world, B, "resign") == "accepted"
    assert org.motion is None and org.levy is None


def test_levies_local_opt_in_and_single_collection(world):
    found(world, owner=C, partner=B)
    found(world)
    pass_motion(world, "levy", owner=C, partner=B, resource="wood")
    pass_motion(world, "levy", resource="wood")
    assert governance.levies(world, B) == {"wood": A}
    assert act(world, B, "gather", resource="wood") == "accepted"
    assert world.organizations[A].treasury["wood"] == 1
    assert world.organizations[C].treasury["wood"] == 0
    assert world.agents[B].inventory["wood"] == 0
    assert act(world, D, "gather", resource="wood") == "accepted"
    assert world.agents[D].inventory["wood"] == 1
    pass_motion(world, "repeal")
    assert governance.levies(world, B) == {"wood": C}
    world.agents[B].location = "spring"
    assert governance.levies(world, B) == {}
    assert act(world, B, "contribute", resource="water") != "accepted"


def test_delegate_reservations_recall_and_one_time_authorization(world):
    org = found(world)
    assert act(world, C, "contribute", resource="food") == "membership_required"
    assert act(world, A, "contribute", resource="food") == "accepted"
    assert act(world, A, "disburse", resource="food", target=B) == "unauthorized"
    pass_motion(world, "elect", target=B)
    assert org.leader == B
    assert (
        act(world, A, "motion", rule="grant", target=A, resource="food") == "accepted"
    )
    assert (
        act(world, B, "disburse", resource="food", target=B)
        == "insufficient_free_funds"
    )
    assert act(world, A, "support") == "accepted"
    restored = World.model_validate_json(world.model_dump_json())
    assert act(restored, B, "support") == "accepted"
    assert act(restored, A, "contribute", resource="food") == "accepted"
    assert act(restored, A, "disburse", resource="food", target=A) == "accepted"
    assert act(restored, A, "disburse", resource="food", target=A) == "unauthorized"
    assert act(restored, B, "disburse", resource="food", target=C) != "accepted"
    assert act(restored, B, "disburse", resource="food", target=A) == "accepted"
    assert act(restored, B, "contribute", resource="water") == "accepted"
    pass_motion(restored, "recall")
    assert act(restored, B, "disburse", resource="water", target=A) == "unauthorized"


def test_sole_owner_must_vote_before_liquidation(world):
    org = found(world)
    assert act(world, B, "contribute", resource="water") == "accepted"
    assert act(world, B, "resign") == "accepted"
    assert act(world, A, "resign") == "treasury_not_empty"
    assert (
        act(world, A, "motion", rule="grant", resource="water", target=A) == "accepted"
    )
    assert org.grant is None
    assert act(world, A, "support") == "accepted"
    assert act(world, A, "disburse", resource="water", target=A) == "accepted"
    assert act(world, A, "resign") == "accepted"
    assert not world.organizations


def test_expiry_is_audited_once(world):
    org = found(world)
    assert act(world, A, "motion", rule="levy", resource="food") == "accepted"
    assert act(world, B, "found", rule="majority") == "accepted"
    world.tick += 47
    assert not governance.expire(world)
    world.tick += 1
    events = governance.expire(world)
    assert [e["proposal"]["action"] for e in events] == [
        "motion_expired",
        "charter_expired",
    ]
    assert not governance.expire(world)
    assert org.motion is None and org.levy is None and B not in world.organizations


def test_private_inventory_hidden_and_actions_bound_to_local_terms(world):
    org = found(world)
    context = perceive(world, A)
    before = governance.view(world, A)
    world.agents[B].inventory["food"] = 100
    assert before == governance.view(world, A)
    before[0]["treasury"]["wood"] = 99
    assert org.treasury["wood"] == 0
    choices = governance.choices(context)
    assert not any(
        action in ("found", "support", "oppose", "disburse") for action, _ in choices
    )
    assert any(action == "motion" for action, _ in choices)
    world.institutions = False
    assert "organizations" not in perceive(world, A)
    assert act(world, B, "contribute", resource="food") == "disabled"
