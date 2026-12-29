"""Public, single-unit orders funded exclusively by enterprise treasuries."""

from __future__ import annotations

from typing import TYPE_CHECKING, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from . import governance

if TYPE_CHECKING:
    from .engine import Proposal
    from .world import World

HOURS = 24
GOODS = ("food", "water", "wood")


class Order(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)
    action: Literal["hire", "vend"]
    author: str = Field(min_length=1)
    location: str = Field(min_length=1)
    resource: governance.Resource
    requested: governance.Resource
    posted_at: int = Field(ge=0)

    @model_validator(mode="after")
    def distinct(self) -> Self:
        if self.resource == self.requested:
            raise ValueError("An order must exchange distinct goods")
        return self

    @property
    def expires(self) -> int:
        return self.posted_at + HOURS


def view(world: World, actor: str) -> list[dict]:
    """Rotate orders in lockstep with the charters visible to this agent."""
    if not world.institutions:
        return []
    agent = world.agents[actor]
    rows = []
    for local in governance.view(world, actor):
        key = local["id"]
        order = world.orders.get(key)
        if (
            not order
            or order.location != agent.location
            or not order.posted_at <= world.tick < order.expires
        ):
            continue
        source = (
            world.sites[agent.location].stock
            if order.action == "hire"
            else agent.inventory
        )
        rows.append(
            {
                "organization": key,
                **order.model_dump(),
                "expires": order.expires,
                "can_retract": agent.age >= 18 and local.get("leader") == actor,
                "can_fulfill": agent.age >= 18
                and order.author != actor
                and source.get(order.requested, 0) > 0,
            }
        )
    return rows


def choices(context: dict) -> list[tuple[str, dict]]:
    if "enterprise_orders" not in context or context["self"]["age"] < 18:
        return []
    options = []
    orders = {o["organization"]: o for o in context["enterprise_orders"]}
    for org in context["organizations"]:
        if org["kind"] != "enterprise" or org["status"] != "active":
            continue
        key = org["id"]
        base = {"organization": [key]}
        if order := orders.get(key):
            for action in ("retract", "fulfill"):
                if order["can_" + action]:
                    options.append((action, base))
            continue
        if org["leader"] != context["id"]:
            continue
        for item in GOODS:
            if org["treasury"][item] <= int(org["reserved"] == item):
                continue
            for action in ("hire", "vend"):
                requests = [
                    k
                    for k in GOODS
                    if k != item
                    and (action == "vend" or context["site"]["stock"].get(k, 0) > 0)
                ]
                if requests:
                    options.append(
                        (action, {**base, "resource": [item], "requested": requests})
                    )
    return options


def apply(world: World, actor: str, p: Proposal) -> str:
    if not world.institutions:
        return "disabled"
    agent = world.agents[actor]
    if agent.age < 18:
        return "adult_required"
    key = p.organization
    if not key or key not in world.organizations:
        return "no_local_enterprise"
    org = world.organizations[key]
    if (
        org.location != agent.location
        or org.kind != "enterprise"
        or org.ratified_at is None
    ):
        return "no_local_enterprise"
    leader = actor == org.leader and actor in org.members
    stock = world.sites[org.location].stock
    if p.action in ("hire", "vend"):
        if not leader:
            return "unauthorized"
        if key in world.orders:
            return "order_pending"
        assert p.resource and p.requested
        if p.resource == p.requested:
            return "identical_resources"
        if org.treasury[p.resource] <= int(org.reserve() == p.resource):
            return "insufficient_free_funds"
        if p.action == "hire" and stock.get(p.requested, 0) < 1:
            return "unavailable"
        world.orders[key] = Order(
            action=p.action,
            author=actor,
            location=org.location,
            resource=p.resource,
            requested=p.requested,
            posted_at=world.tick,
        )
        org.treasury[p.resource] -= 1
        return "accepted"

    order = world.orders.get(key)
    if (
        not order
        or order.location != agent.location
        or not order.posted_at <= world.tick < order.expires
    ):
        return "no_local_order"
    if p.action == "retract":
        if not leader:
            return "unauthorized"
        org.treasury[order.resource] += 1
    elif p.action == "fulfill":
        if actor == order.author:
            return "self_fulfillment"
        source = stock if order.action == "hire" else agent.inventory
        if source.get(order.requested, 0) < 1:
            return "unavailable" if order.action == "hire" else "insufficient_inventory"
        source[order.requested] -= 1
        org.treasury[order.requested] += 1
        agent.inventory[order.resource] = agent.inventory.get(order.resource, 0) + 1
    else:
        return "invalid_action"
    del world.orders[key]
    return "accepted"


def expire(world: World) -> list[dict]:
    """Return each unfilled order to its original organization, independent of office."""
    events = []
    for key, order in sorted(world.orders.items()):
        if world.tick < order.expires:
            continue
        org = world.organizations[key]
        before = org.model_dump()
        org.treasury[order.resource] += 1
        del world.orders[key]
        events.append(
            {
                "tick": world.tick,
                "actor": order.author,
                "location": org.location,
                "source": "enterprise",
                "trigger": "deadline",
                "outcome": "expired",
                "proposal": {
                    "action": "order_expired",
                    "organization": key,
                    "resource": order.resource,
                    "requested": order.requested,
                    "summary": "Unused escrow returned to enterprise treasury",
                },
                "order_before": order.model_dump(),
                "order_after": None,
                "organization_before": before,
                "organization_after": org.model_dump(),
            }
        )
    return events
