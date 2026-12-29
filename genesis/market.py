"""Optional local order boards. Every live contract holds exactly one unit."""

from __future__ import annotations

from typing import TYPE_CHECKING, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

if TYPE_CHECKING:
    from .engine import Proposal
    from .world import World

Resource = Literal["food", "water", "wood"]
POSTINGS = {"post_job": "job", "lend": "loan", "list_goods": "sale"}
TAKE = {"job": "work", "loan": "borrow", "sale": "buy"}
ORDER_HOURS = 24
LOAN_HOURS = 48
PUBLIC_LIMIT = 4


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)
    kind: Literal["job", "loan", "sale"]
    location: str
    resource: Resource
    requested: Resource
    posted_at: int = Field(ge=0)
    expires: int = Field(ge=0)
    borrower: str | None = Field(default=None, min_length=1)

    @model_validator(mode="after")
    def valid(self) -> Self:
        if self.resource == self.requested:
            raise ValueError("Exchange requires distinct resources")
        if self.borrower is None:
            if self.expires != self.posted_at + ORDER_HOURS:
                raise ValueError("Invalid listing duration")
        elif self.kind != "loan" or not (
            self.posted_at <= self.expires - LOAN_HOURS < self.posted_at + ORDER_HOURS
        ):
            raise ValueError("Invalid loan period")
        return self

    @property
    def escrow(self) -> Resource:
        return self.requested if self.borrower else self.resource


def view(world: World, actor: str) -> list[dict]:
    """Show own obligations and a rotating selection of open local listings."""
    agent = world.agents[actor]
    personal, local = [], []
    for issuer, contract in sorted(world.contracts.items()):
        if not contract.posted_at <= world.tick < contract.expires:
            continue
        if actor in (issuer, contract.borrower):
            group = personal
        elif contract.borrower is None and agent.location == contract.location:
            group = local
        else:
            continue
        group.append({"issuer": issuer, **contract.model_dump(exclude_none=True)})
    if len(local) > PUBLIC_LIMIT:
        start = (agent.turns * PUBLIC_LIMIT) % len(local)
        local = (local[start:] + local[:start])[:PUBLIC_LIMIT]
    return personal + local


def choices(context: dict) -> list[tuple[str, dict]]:
    if "contracts" not in context or context["self"]["age"] < 18:
        return []
    actor = context["id"]
    inventory = context["self"]["inventory"]
    location = context["self"]["location"]
    held = [k for k, v in sorted(inventory.items()) if v]
    stock = context["site"]["stock"]
    records = context["contracts"]
    debtor = any(c.get("borrower") == actor for c in records)
    options = []
    if not any(c["issuer"] == actor for c in records):
        for action in POSTINGS:
            for resource in held:
                requested = [
                    k
                    for k in ("food", "water", "wood")
                    if k != resource and (action != "post_job" or stock.get(k, 0))
                ]
                if requested:
                    options.append(
                        (action, {"resource": [resource], "requested": requested})
                    )
    targets: dict[str, list[str]] = {}
    for c in records:
        if c["location"] != location:
            continue
        if c["issuer"] == actor:
            if not c.get("borrower"):
                options.append(("cancel", {}))
            continue
        if c.get("borrower"):
            if c["borrower"] != actor or c["resource"] not in held:
                continue
            action = "repay"
        else:
            action = TAKE[c["kind"]]
            available = stock if action == "work" else inventory
            if not available.get(c["requested"], 0) or (action == "borrow" and debtor):
                continue
        targets.setdefault(action, []).append(c["issuer"])
    return options + [(action, {"target": ids}) for action, ids in targets.items()]


def apply(world: World, actor: str, p: Proposal) -> str:
    """Validate access and settlement before moving any units."""
    if not world.institutions:
        return "disabled"
    agent = world.agents[actor]
    if agent.age < 18:
        return "adult_required"
    inventory = agent.inventory
    stock = world.sites[agent.location].stock
    if p.action in POSTINGS:
        assert p.resource and p.requested
        if actor in world.contracts:
            return "order_pending"
        if p.resource == p.requested:
            return "identical_resources"
        if not inventory.get(p.resource, 0):
            return "insufficient_inventory"
        if p.action == "post_job" and not stock.get(p.requested, 0):
            return "unavailable"
        world.contracts[actor] = Contract(
            kind=POSTINGS[p.action],
            location=agent.location,
            resource=p.resource,
            requested=p.requested,
            posted_at=world.tick,
            expires=world.tick + ORDER_HOURS,
        )
        inventory[p.resource] -= 1
        return "accepted"

    issuer = actor if p.action == "cancel" else p.target
    if not issuer or (issuer == actor and p.action != "cancel"):
        return "invalid_recipient"
    contract = world.contracts.get(issuer)
    if (
        not contract
        or contract.location != agent.location
        or not contract.posted_at <= world.tick < contract.expires
        or (contract.borrower and actor not in (issuer, contract.borrower))
    ):
        return "no_local_order"
    owner = world.agents[issuer]
    item, requested = contract.resource, contract.requested
    if p.action == "cancel" and not contract.borrower:
        inventory[item] += 1
        del world.contracts[issuer]
        return "accepted"
    if contract.borrower:
        if p.action != "repay" or actor != contract.borrower:
            return "active_loan"
        if not inventory.get(item, 0):
            return "insufficient_inventory"
        inventory[item] -= 1
        owner.inventory[item] += 1
        inventory[requested] += 1
        del world.contracts[issuer]
    elif p.action != TAKE[contract.kind]:
        return "incorrect_order"
    elif p.action == "borrow":
        if any(c.borrower == actor for c in world.contracts.values()):
            return "existing_loan"
        if not inventory.get(requested, 0):
            return "insufficient_inventory"
        world.contracts[issuer] = Contract(
            **{
                **contract.model_dump(),
                "borrower": actor,
                "expires": world.tick + LOAN_HOURS,
            }
        )
        inventory[requested] -= 1
        inventory[item] += 1
    else:
        source = stock if p.action == "work" else inventory
        if not source.get(requested, 0):
            return "unavailable" if p.action == "work" else "insufficient_inventory"
        source[requested] -= 1
        owner.inventory[requested] += 1
        inventory[item] += 1
        del world.contracts[issuer]
    owner.remember(
        {
            "hour": world.tick,
            "location": contract.location,
            "from": actor,
            "action": p.action,
            "resource": item,
            "requested": requested,
        }
    )
    return "accepted"


def expire(world: World) -> list[dict]:
    """Release expired escrow once, before the next decision round."""
    events = []
    for issuer, contract in sorted(world.contracts.items()):
        if world.tick < contract.expires:
            continue
        default = contract.borrower is not None
        action = "default" if default else "expire"
        proposal = {
            "action": action,
            "resource": contract.resource,
            "requested": contract.requested,
            "summary": "Collateral paid to lender"
            if default
            else "Unused escrow returned to issuer",
        }
        if contract.borrower:
            proposal["target"] = contract.borrower
        event = {
            "tick": world.tick,
            "actor": issuer,
            "location": contract.location,
            "source": "market",
            "trigger": "deadline",
            "outcome": "applied",
            "proposal": proposal,
            "contract_before": contract.model_dump(),
            "contract_after": None,
        }
        world.agents[issuer].inventory[contract.escrow] += 1
        del world.contracts[issuer]
        world.agents[issuer].remember(event)
        if contract.borrower:
            world.agents[contract.borrower].remember(
                {
                    "hour": world.tick,
                    "location": contract.location,
                    "from": issuer,
                    "action": action,
                    "resource": contract.resource,
                    "requested": contract.requested,
                }
            )
        events.append(event)
    return events
