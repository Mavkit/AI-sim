"""Authoritative transition rules. A caller commits the returned hour as one unit."""

import json
from random import Random
from typing import Literal, Protocol, Self

from pydantic import Field, ValidationError, model_validator

from .gateway import GatewayError
from .world import Experiment, Record, Resource, World, perceive


class Provider(Protocol):
    def decide(self, context: dict, schema: dict) -> tuple[str, dict]: ...


class Proposal(Record):
    action: Literal["move", "rest", "consume", "gather", "give", "say"]
    summary: str = Field(min_length=1, max_length=160)
    resource: Resource | None = None
    target: str | None = Field(default=None, min_length=1, max_length=24)
    message: str | None = Field(default=None, min_length=1, max_length=200)

    @model_validator(mode="after")
    def arguments(self) -> Self:
        expected = {
            "move": {"target"},
            "rest": set(),
            "gather": {"resource"},
            "consume": {"resource"},
            "give": {"resource", "target"},
            "say": {"target", "message"},
        }
        if (
            self.model_dump(exclude_none=True).keys() - {"action", "summary"}
            != expected[self.action]
        ):
            raise ValueError("Incorrect action arguments")
        for text in (self.message, self.summary, self.target):
            if text and not text.isprintable():
                raise ValueError("Control character")
        return self


SCHEMA = Proposal.model_json_schema()


def apply(world: World, actor: str, p: Proposal) -> str:
    agent = world.agents[actor]
    site = world.sites[agent.location]
    item = p.resource
    if p.action == "move":
        if p.target not in site.routes:
            return "unreachable"
        agent.location = p.target
    elif p.action == "gather":
        assert item is not None
        if not site.stock.get(item, 0):
            return "unavailable"
        site.stock[item] -= 1
        agent.inventory[item] += 1
    elif p.action == "consume":
        assert item is not None
        if item not in agent.needs or not agent.inventory[item]:
            return "cannot_consume"
        agent.inventory[item] -= 1
        agent.needs[item] = max(0, agent.needs[item] - 50)
    elif p.action in ("give", "say"):
        assert p.target is not None
        peer = world.agents.get(p.target)
        if peer is None or peer is agent or peer.location != agent.location:
            return "invalid_recipient"
        if p.action == "give":
            assert item is not None
            if not agent.inventory[item]:
                return "insufficient_inventory"
            agent.inventory[item] -= 1
            peer.inventory[item] += 1
        for person, other in [(agent, p.target), (peer, actor)]:
            person.contacts[other] = person.contacts.get(other, 0) + 1
        peer.remember(
            {
                "hour": world.tick,
                "from": actor,
                **p.model_dump(exclude_none=True, exclude={"summary", "target"}),
            }
        )
    return "accepted"


def advance(
    current: World, config: Experiment, provider: Provider
) -> tuple[World, list[dict]]:
    if (
        current.tick >= config.duration_hours
        or current.decisions >= config.max_decisions
    ):
        raise ValueError("Run limit reached")
    world = current.model_copy(deep=True)
    world.tick += 1
    events = []
    for agent in world.agents.values():
        for item, rate in (("food", 4), ("water", 6)):
            agent.needs[item] = min(100, agent.needs[item] + rate)
    if (world.tick - 1) % config.decision_interval:
        return world, events
    order = sorted(world.agents)
    Random(f"{config.seed}:{world.tick}").shuffle(order)
    for actor in order:
        if world.decisions >= config.max_decisions:
            break
        agent = world.agents[actor]
        world.decisions += 1
        event = {
            "tick": world.tick,
            "actor": actor,
            "location": agent.location,
            "proposal": None,
        }
        try:
            raw, event["usage"] = provider.decide(perceive(world, actor), SCHEMA)
            if config.record_responses:
                # Escape strings that PostgreSQL JSONB cannot represent.
                event["response_json"] = json.dumps(raw)
            proposal = Proposal.model_validate_json(raw)
            event["proposal"] = proposal.model_dump(exclude_none=True)
            event["outcome"] = apply(world, actor, proposal)
        except ValidationError:
            event["outcome"] = "invalid_proposal"
        except GatewayError as exc:
            event.update(
                outcome="provider_error",
                error=str(exc),
                usage={"attempts": exc.attempts, "latency_ms": exc.latency_ms},
            )
        agent.remember(
            {k: event[k] for k in ("tick", "location", "proposal", "outcome")}
        )
        events.append(event)
    return world, events
