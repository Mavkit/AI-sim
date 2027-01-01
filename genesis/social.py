"""Local, consent-based exchanges and private, directional social judgments."""

from __future__ import annotations

from typing import TYPE_CHECKING, Literal

from pydantic import BaseModel, ConfigDict, Field

if TYPE_CHECKING:
    from .engine import Proposal
    from .world import Agent, World

OFFER_HOURS = 48
VIEW_LIMIT = 6
MUTUAL_THRESHOLD = 15


class Bond(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")
    trust: int = Field(default=0, ge=-100, le=100)
    affinity: int = Field(default=0, ge=-100, le=100)
    last_tick: int = Field(default=0, ge=0)


class Offer(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid", frozen=True)
    resource: Literal["food", "water", "wood"]
    requested: Literal["food", "water", "wood"]
    tick: int = Field(ge=0)

    def active(self, tick: int) -> bool:
        return self.tick <= tick < self.tick + OFFER_HOURS


def _update(person: Agent, other: str, tick: int, trust: int, affinity: int) -> None:
    previous = person.bonds.get(other, Bond())
    person.contacts[other] = person.contacts.get(other, 0) + 1
    person.bonds[other] = Bond(
        last_tick=tick,
        trust=max(-100, min(100, previous.trust + trust)),
        affinity=max(-100, min(100, previous.affinity + affinity)),
    )


def relationship(world: World, actor: str, peer: str) -> str | None:
    """Observer-only classification. A single agent cannot see the reverse bond."""
    a = world.agents[actor].bonds.get(peer)
    b = world.agents[peer].bonds.get(actor)
    if not a or not b or actor == peer:
        return None
    scores = a.trust, a.affinity, b.trust, b.affinity
    if min(scores) >= MUTUAL_THRESHOLD:
        return "friendship"
    if max(scores) <= -MUTUAL_THRESHOLD:
        return "rivalry"
    return None


def interact(world: World, actor: str, p: Proposal) -> str:
    """Apply an already schema-validated proposal or reject without side effects."""
    agent = world.agents[actor]
    target = p.target
    assert target is not None
    peer = world.agents.get(target)
    if peer is None or peer is agent or peer.location != agent.location:
        return "invalid_recipient"

    tick = world.tick
    received = {
        "hour": tick,
        "location": agent.location,
        "from": actor,
        "action": p.action,
    }
    # An actor's appraisal stays private. Only concrete transfers affect the other side.
    direction = {"warm": 1, "cold": -1}.get(p.attitude, 0)
    trust = direction * (4 + round(2 * agent.traits.get("trust", 0.5)))
    affinity = direction * (5 + round(2 * agent.traits.get("empathy", 0.5)))
    peer_trust = peer_affinity = 0
    if p.action == "say":
        received["message"] = p.message
    elif p.action in {"give", "offer"}:
        assert p.resource is not None
        if agent.inventory.get(p.resource, 0) < 1:
            return "insufficient_inventory"
        received["resource"] = p.resource
        if p.action == "give":
            agent.inventory[p.resource] -= 1
            peer.inventory[p.resource] = peer.inventory.get(p.resource, 0) + 1
            peer_trust, peer_affinity = 5, 7
        else:
            assert p.requested is not None
            if p.resource == p.requested:
                return "identical_resources"
            previous = peer.offers.get(actor)
            if previous and previous.active(tick):
                return "offer_pending"
            peer.offers[actor] = Offer(
                resource=p.resource, requested=p.requested, tick=tick
            )
            received["requested"] = p.requested
    elif p.action in {"accept", "decline"}:
        offer = agent.offers.get(target)
        if not offer or not offer.active(tick):
            return "no_active_offer"
        item, payment = offer.resource, offer.requested
        if p.action == "accept":
            # No reservation on offer. Recheck both balances before either debit.
            if agent.inventory.get(payment, 0) < 1 or peer.inventory.get(item, 0) < 1:
                return "trade_unavailable"
            agent.inventory[payment] -= 1
            peer.inventory[item] -= 1
            agent.inventory[item] = agent.inventory.get(item, 0) + 1
            peer.inventory[payment] = peer.inventory.get(payment, 0) + 1
            trust += 7
            affinity += 3
            peer_trust, peer_affinity = 7, 3
        del agent.offers[target]
        received.update(resource=item, requested=payment)
    else:
        raise ValueError("Unknown social action")

    _update(agent, target, tick, trust, affinity)
    _update(peer, actor, tick, peer_trust, peer_affinity)
    peer.remember(received)
    return "accepted"


def view(agent: Agent, peers: list[str], tick: int) -> dict:
    """Project local evidence, prioritizing expiring offers and recent contacts."""
    visible = set(peers)
    offers = sorted(
        (o.tick, key)
        for key, o in agent.offers.items()
        if key in visible and o.active(tick)
    )[:VIEW_LIMIT]
    pending = {
        key: {
            "resource": agent.offers[key].resource,
            "requested": agent.offers[key].requested,
            "expires": start + OFFER_HOURS,
        }
        for start, key in offers
    }
    recent = sorted(
        visible.intersection(agent.bonds),
        key=lambda key: (key not in pending, -agent.bonds[key].last_tick, key),
    )[:VIEW_LIMIT]
    return {
        "bonds": {
            key: {
                **agent.bonds[key].model_dump(),
                "contacts": agent.contacts.get(key, 0),
            }
            for key in recent
        },
        "offers": pending,
    }


Pact = Literal[
    "romance",
    "marriage",
    "family",
    "alliance",
    "truce",
    "tradition",
    "belief",
    "currency",
    "union",
    "community_name",
    "trade_agreement",
    "boundary",
]
REGIONAL_PACTS = {"union", "community_name", "trade_agreement", "boundary"}
PACT_ACTIONS = {"invite", "agree", "refuse", "leave_pact"}


class Invitation(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid", frozen=True)
    pact: Pact
    terms: str = Field(min_length=1, max_length=40)
    tick: int = Field(ge=0)


def pact_view(agent: Agent, peers: list[str], tick: int) -> dict:
    return {
        "rules": "Invite an adult to a pact with title describing terms. Agree or refuse by sender. Either can leave. Currency names a barter standard only.",
        "invitations": {
            key: agent.invitations[key].model_dump()
            for key in peers
            if key in agent.invitations
            and tick - agent.invitations[key].tick < OFFER_HOURS
        },
        "active": {key: dict(terms) for key, terms in agent.pacts.items()},
    }


def pact_action(world: World, actor: str, p: Proposal) -> str:
    target = p.target
    assert target is not None
    agent = world.agents[actor]
    peer = world.agents.get(target)
    if not world.voluntary_pacts or (p.pact in REGIONAL_PACTS and not world.atlas):
        return "disabled"
    if not peer or peer is agent or min(agent.age, peer.age) < 18:
        return "invalid_recipient"
    if "continuity" in world.atlas and p.action in {"invite", "agree"}:
        from .generations import eligible

        kind = (
            p.pact
            if p.action == "invite"
            else getattr(agent.invitations.get(target), "pact", None)
        )
        if kind in {"family", "marriage", "romance"} and not eligible(
            world, actor, target
        ):
            return "invalid_recipient"
    if p.action == "leave_pact":
        if p.pact not in agent.pacts.get(target, {}):
            return "no_pact"
        for person, key in ((agent, target), (peer, actor)):
            del person.pacts[key][p.pact]
            if not person.pacts[key]:
                del person.pacts[key]
    elif peer.location != agent.location:
        return "invalid_recipient"
    elif p.action == "invite":
        assert p.pact and p.title
        prior = peer.invitations.get(actor)
        if prior and world.tick - prior.tick < OFFER_HOURS:
            return "invitation_pending"
        if p.pact in agent.pacts.get(target, {}):
            return "already_agreed"
        peer.invitations[actor] = Invitation(
            pact=p.pact, terms=p.title, tick=world.tick
        )
    else:
        invite = agent.invitations.get(target)
        if not invite or not 0 < world.tick - invite.tick < OFFER_HOURS:
            return "no_invitation"
        if p.action == "agree":
            if invite.pact in agent.pacts.get(target, {}):
                return "already_agreed"
            agent.pacts.setdefault(target, {})[invite.pact] = invite.terms
            peer.pacts.setdefault(actor, {})[invite.pact] = invite.terms
            reverse = peer.invitations.get(actor)
            if reverse and reverse.pact == invite.pact:
                del peer.invitations[actor]
        del agent.invitations[target]
    peer.remember(
        {
            "hour": world.tick,
            "action": p.action,
            "from": actor,
            "pact": p.pact or invite.pact,
            "location": peer.location,
        }
    )
    return "accepted"
