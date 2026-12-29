"""One voluntary storehouse per site. Only a second participant can ratify it."""

from __future__ import annotations

from typing import TYPE_CHECKING, Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

if TYPE_CHECKING:
    from .engine import Proposal
    from .world import World

CHARTER_HOURS = 48
FOUNDER_WOOD = 2
PARTNER_WOOD = 1
BUILD_COST = FOUNDER_WOOD + PARTNER_WOOD
Resource = Literal["food", "water", "wood"]
Amount = Annotated[int, Field(ge=0)]


class Storehouse(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    founder: str
    proposed_at: int = Field(ge=0)
    built_at: int | None = Field(default=None, ge=0)
    members: list[str] = Field(default_factory=list)
    materials: dict[Literal["wood"], Amount] = Field(
        default_factory=lambda: {"wood": 0}
    )
    stock: dict[Resource, Amount] = Field(
        default_factory=lambda: {"food": 0, "water": 0, "wood": 0}
    )

    @model_validator(mode="after")
    def valid_state(self) -> Self:
        if set(self.stock) != {"food", "water", "wood"}:
            raise ValueError("Incomplete storehouse balances")
        if self.built_at is None:
            if (
                self.members
                or any(self.stock.values())
                or self.materials != {"wood": 0}
            ):
                raise ValueError("An unratified proposal cannot own property")
        elif not (
            self.proposed_at <= self.built_at < self.proposed_at + CHARTER_HOURS
            and self.members
            and len(set(self.members)) == len(self.members)
            and self.materials == {"wood": BUILD_COST}
        ):
            raise ValueError("Invalid storehouse charter")
        return self


def _local(world: World, actor: str) -> Storehouse | None:
    house = world.commons.get(world.agents[actor].location)
    if (
        house
        and house.built_at is None
        and world.tick >= house.proposed_at + CHARTER_HOURS
    ):
        return None
    return house


def view(world: World, actor: str) -> dict:
    """Disclose local terms and public balances, never a partner's ability to pay."""
    agent = world.agents[actor]
    house = _local(world, actor)
    actions: list[str] = []
    result = {
        "status": "none",
        "member": False,
        "members": 0,
        "stock": {},
        "materials": {},
        "actions": actions,
        "terms": "Propose a shared storehouse for 48h. Pledge 2 wood, paid only if another adult joins here with 1 wood. Open membership and shared withdrawals.",
    }
    if house is None:
        if agent.age >= 18 and agent.inventory.get("wood", 0) >= FOUNDER_WOOD:
            actions.append("propose")
    elif house.built_at is None:
        result.update(
            status="proposed",
            founder=house.founder,
            expires=house.proposed_at + CHARTER_HOURS,
            terms="Join here with 1 wood. Founder pays 2. Later membership free. Members may withdraw shared stock. Founder may exit to cancel.",
        )
        founder = world.agents.get(house.founder)
        if actor == house.founder:
            actions.append("exit")
        elif (
            agent.age >= 18
            and agent.inventory.get("wood", 0) >= PARTNER_WOOD
            and founder
            and founder.location == agent.location
        ):
            actions.append("join")
    else:
        member = actor in house.members
        result.update(
            status="active",
            member=member,
            members=len(house.members),
            stock=house.stock.copy(),
            materials=house.materials.copy(),
            terms="Join free. Members may deposit or withdraw one unit. Exit gives up ownership. Last owner must empty stock before exit to recover 3 wood.",
        )
        if member:
            if any(agent.inventory.values()):
                actions.append("deposit")
            if any(house.stock.values()):
                actions.append("withdraw")
            if len(house.members) > 1 or not any(house.stock.values()):
                actions.append("exit")
        elif agent.age >= 18:
            actions.append("join")
    return result


def apply(world: World, actor: str, p: Proposal) -> str:
    """Apply one local decision. No cost, ownership or memory change on rejection."""
    agent = world.agents[actor]
    site = agent.location
    house = _local(world, actor)
    if agent.age < 18:
        return "adult_required"
    if p.action == "propose":
        if house:
            return "site_occupied"
        if agent.inventory.get("wood", 0) < FOUNDER_WOOD:
            return "insufficient_inventory"
        world.commons[site] = Storehouse(founder=actor, proposed_at=world.tick)
    elif house is None:
        return "no_local_charter"
    elif house.built_at is None:
        if actor == house.founder and p.action == "exit":
            del world.commons[site]
            return "accepted"
        if actor == house.founder or p.action != "join":
            return "awaiting_partner"
        founder = world.agents.get(house.founder)
        if (
            not founder
            or founder.location != site
            or founder.age < 18
            or founder.inventory.get("wood", 0) < FOUNDER_WOOD
            or agent.inventory.get("wood", 0) < PARTNER_WOOD
        ):
            return "construction_unavailable"
        # Validate the new charter before debiting either participant.
        built = Storehouse(
            founder=house.founder,
            proposed_at=house.proposed_at,
            built_at=world.tick,
            members=[house.founder, actor],
            materials={"wood": BUILD_COST},
        )
        founder.inventory["wood"] -= FOUNDER_WOOD
        agent.inventory["wood"] -= PARTNER_WOOD
        world.commons[site] = built
        founder.remember(
            {
                "hour": world.tick,
                "from": actor,
                "location": site,
                "action": "join",
                "resource": "wood",
            }
        )
    elif p.action == "join":
        if actor in house.members:
            return "already_member"
        house.members.append(actor)
    elif actor not in house.members:
        return "membership_required"
    elif p.action == "exit":
        if len(house.members) > 1:
            house.members.remove(actor)
        elif any(house.stock.values()):
            return "stock_remaining"
        else:
            agent.inventory["wood"] = (
                agent.inventory.get("wood", 0) + house.materials["wood"]
            )
            del world.commons[site]
    elif p.action in {"deposit", "withdraw"}:
        item = p.resource
        assert item is not None
        source, destination = (
            (agent.inventory, house.stock)
            if p.action == "deposit"
            else (house.stock, agent.inventory)
        )
        if source.get(item, 0) < 1:
            return "insufficient_inventory" if p.action == "deposit" else "empty_stock"
        source[item] -= 1
        destination[item] = destination.get(item, 0) + 1
    else:
        raise ValueError("Unknown storehouse action")
    return "accepted"
