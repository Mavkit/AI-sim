"""Local organizations, explicit votes and resource-backed spending powers."""

from __future__ import annotations

from typing import TYPE_CHECKING, Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

if TYPE_CHECKING:
    from .engine import Proposal
    from .world import World

Resource = Literal["food", "water", "wood"]
Rule = Literal["majority", "unanimity", "levy", "repeal", "elect", "recall", "grant"]
HOURS = 48
LIMIT = 3


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class Grant(Record):
    target: str
    resource: Resource


class Motion(Record):
    rule: Rule
    proposed_at: int
    electorate: list[str]
    support: list[str] = Field(default_factory=list)
    oppose: list[str] = Field(default_factory=list)
    target: str | None = None
    resource: Resource | None = None

    def eligible(self, actor: str) -> bool:
        return (
            actor in self.electorate
            and actor not in self.support
            and actor not in self.oppose
        )


class Organization(Record):
    title: str = Field(min_length=1, max_length=40)
    kind: Literal["club", "enterprise", "council"]
    rule: Literal["majority", "unanimity"]
    location: str
    proposed_at: int
    ratified_at: int | None = None
    members: list[str] = Field(default_factory=list)
    leader: str | None = None
    levy: Resource | None = None
    treasury: dict[Resource, Annotated[int, Field(ge=0)]] = Field(
        default_factory=lambda: {"food": 0, "water": 0, "wood": 0}
    )
    grant: Grant | None = None
    motion: Motion | None = None

    def threshold(self) -> int:
        assert self.motion
        n = len(self.motion.electorate)
        return n if self.rule == "unanimity" else n // 2 + 1

    def reserve(self) -> Resource | None:
        if self.grant:
            return self.grant.resource
        if self.motion and self.motion.rule == "grant":
            return self.motion.resource
        return None


def expire(world: World) -> list[dict]:
    events = []
    for key, org in sorted(world.organizations.items()):
        before = org.model_dump()
        if org.ratified_at is None and world.tick >= org.proposed_at + HOURS:
            del world.organizations[key]
            action = "charter_expired"
        elif org.motion and world.tick >= org.motion.proposed_at + HOURS:
            org.motion = None
            action = "motion_expired"
        else:
            continue
        events.append(
            {
                "tick": world.tick,
                "actor": key,
                "location": org.location,
                "source": "governance",
                "outcome": "expired",
                "proposal": {
                    "action": action,
                    "organization": key,
                    "summary": f"{org.title} reached its 48-hour deadline",
                },
                "organization_before": before,
                "organization_after": org.model_dump()
                if key in world.organizations
                else None,
            }
        )
    return events


def _vote(org: Organization, actor: str, support: bool, tick: int) -> str:
    motion = org.motion
    if not motion or tick >= motion.proposed_at + HOURS or not motion.eligible(actor):
        return "ineligible_ballot"
    (motion.support if support else motion.oppose).append(actor)
    threshold = org.threshold()
    if len(motion.support) >= threshold:
        rule = motion.rule
        if rule in ("majority", "unanimity"):
            org.rule = rule
        elif rule in ("levy", "repeal"):
            org.levy = motion.resource if rule == "levy" else None
        elif rule in ("elect", "recall"):
            org.leader = motion.target if rule == "elect" else None
        elif rule == "grant":
            assert motion.target and motion.resource
            org.grant = Grant(target=motion.target, resource=motion.resource)
        org.motion = None
    elif len(motion.electorate) - len(motion.oppose) < threshold:
        org.motion = None
    return "accepted"


def _nearby(world: World, org: Organization, actor: str) -> list[str]:
    peers = [
        k
        for k in org.members
        if k != actor and world.agents[k].location == org.location
    ]
    if len(peers) > 8:
        i = world.tick % len(peers)
        peers = (peers[i:] + peers[:i])[:8]
    return peers


def apply(world: World, actor: str, p: Proposal) -> str:
    if not world.institutions:
        return "disabled"
    person = world.agents[actor]
    if person.age < 18:
        return "adult_required"
    location = person.location
    tick = world.tick
    if p.action == "found":
        if actor in world.organizations:
            return "existing_charter"
        if (
            p.rule not in ("majority", "unanimity")
            or not p.title
            or len(p.title) > 40
            or not p.kind
        ):
            return "invalid_charter"
        world.organizations[actor] = Organization(
            title=p.title, kind=p.kind, rule=p.rule, location=location, proposed_at=tick
        )
        return "accepted"

    key = p.organization
    if (
        not key
        or key not in world.organizations
        or world.organizations[key].location != location
    ):
        return "no_local_charter"
    org = world.organizations[key]
    if p.target and p.target != actor and p.target not in _nearby(world, org, actor):
        return "local_member_required"
    if org.ratified_at is None:
        if tick >= org.proposed_at + HOURS:
            return "expired_charter"
        if actor == key and p.action == "resign":
            del world.organizations[key]
        elif (
            p.action == "enlist"
            and actor != key
            and world.agents[key].location == location
            and world.agents[key].age >= 18
        ):
            org.members = [key, actor]
            org.ratified_at = tick
            world.agents[key].remember(
                {
                    "hour": tick,
                    "action": "enlist",
                    "location": location,
                    "from": actor,
                    "organization": key,
                }
            )
        else:
            return "pending_charter"
    elif p.action == "enlist":
        if actor in org.members:
            return "already_member"
        org.members.append(actor)
    elif actor not in org.members:
        return "membership_required"
    elif p.action == "resign":
        if len(org.members) == 1:
            if key in world.orders:
                return "order_pending"
            if any(org.treasury.values()):
                return "treasury_not_empty"
            del world.organizations[key]
        else:
            org.members.remove(actor)
            if org.motion and actor in org.motion.electorate:
                org.motion = None
            if actor == org.leader:
                org.leader = None
            if org.grant and org.grant.target == actor:
                org.grant = None
    elif p.action == "motion":
        if org.motion:
            return "vote_pending"
        if p.rule in ("elect", "grant") and p.target not in org.members:
            return "member_target_required"
        if p.rule == "grant" and (org.grant or not org.treasury.get(p.resource, 0)):
            return "grant_unavailable"
        if (
            p.rule == org.rule
            or (p.rule == "recall" and not org.leader)
            or (p.rule == "repeal" and not org.levy)
        ):
            return "unchanged_policy"
        org.motion = Motion(
            rule=p.rule,
            target=p.target,
            resource=p.resource,
            electorate=sorted(org.members),
            proposed_at=tick,
        )
    elif p.action in ("support", "oppose"):
        return _vote(org, actor, p.action == "support", tick)
    elif p.action == "contribute":
        if not p.resource or person.inventory.get(p.resource, 0) < 1:
            return "insufficient_inventory"
        person.inventory[p.resource] -= 1
        org.treasury[p.resource] += 1
    elif p.action == "disburse":
        item = p.resource
        if (
            not item
            or p.target not in org.members
            or world.agents[p.target].location != location
        ):
            return "local_member_required"
        recipient = world.agents[p.target]
        authorized = (
            org.grant and org.grant.target == p.target and org.grant.resource == item
        )
        if not authorized and actor != org.leader:
            return "unauthorized"
        if org.treasury[item] <= int(not authorized and item == org.reserve()):
            return "insufficient_free_funds"
        if authorized:
            org.grant = None
        org.treasury[item] -= 1
        recipient.inventory[item] = recipient.inventory.get(item, 0) + 1
        if p.target != actor:
            recipient.remember(
                {
                    "hour": tick,
                    "action": "disburse",
                    "location": location,
                    "from": actor,
                    "resource": item,
                    "organization": key,
                }
            )
    else:
        return "invalid_action"
    return "accepted"


def levies(world: World, actor: str) -> dict[Resource, str]:
    """At most one collector per item, ordered by stable founder ID."""
    if not world.institutions:
        return {}
    result = {}
    for key, org in sorted(world.organizations.items()):
        if (
            org.location == world.agents[actor].location
            and org.levy
            and actor in org.members
            and org.ratified_at is not None
        ):
            result.setdefault(org.levy, key)
    return result


def collect(world: World, actor: str, item: Resource) -> str | None:
    """Called only after a successful gather credited this actor."""
    inventory = world.agents[actor].inventory
    key = levies(world, actor).get(item)
    if not key or not inventory.get(item, 0):
        return None
    inventory[item] -= 1
    world.organizations[key].treasury[item] += 1
    return key


def view(world: World, actor: str) -> list[dict]:
    agent = world.agents[actor]
    keys = sorted(
        k for k, o in world.organizations.items() if o.location == agent.location
    )
    if len(keys) > LIMIT:
        start = agent.turns * LIMIT % len(keys)
        keys = (keys[start:] + keys[:start])[:LIMIT]
    rows = []
    for key in keys:
        org = world.organizations[key]
        row = {"id": key, "title": org.title, "kind": org.kind, "rule": org.rule}
        if org.ratified_at is None:
            row.update(
                status="pending",
                expires=org.proposed_at + HOURS,
                founder_present=world.agents[key].location == agent.location,
            )
        else:
            row.update(
                status="active",
                member=actor in org.members,
                members=len(org.members),
                nearby=_nearby(world, org, actor),
                leader=org.leader,
                levy=org.levy,
                treasury=org.treasury.copy(),
                grant=org.grant.model_dump() if org.grant else None,
                reserved=org.reserve(),
                motion=None,
            )
            if m := org.motion:
                row["motion"] = {
                    "rule": m.rule,
                    "target": m.target,
                    "resource": m.resource,
                    "expires": m.proposed_at + HOURS,
                    "can_vote": m.eligible(actor),
                    "support": len(m.support),
                    "oppose": len(m.oppose),
                    "required": org.threshold(),
                }
        rows.append(row)
    return rows


def choices(context: dict) -> list[tuple[str, dict]]:
    actor = context["id"]
    inventory = context["self"]["inventory"]
    held = sorted(k for k, v in inventory.items() if v)
    options = []
    if context.get("can_found", True) and not any(
        o["id"] == actor for o in context["organizations"]
    ):
        options.append(
            (
                "found",
                {
                    "title": None,
                    "kind": ["club", "enterprise", "council"],
                    "rule": ["majority", "unanimity"],
                },
            )
        )
    for row in context["organizations"]:
        key = row["id"]
        base = {"organization": [key]}
        if row["status"] == "pending":
            if key == actor:
                options.append(("resign", base))
            elif row["founder_present"]:
                options.append(("enlist", base))
            continue
        if not row["member"]:
            options.append(("enlist", base))
            continue
        targets = [actor, *row["nearby"]]
        funds = sorted(k for k, v in row["treasury"].items() if v)
        if row["members"] > 1 or (
            not funds
            and not any(
                order["organization"] == key
                for order in context.get("enterprise_orders", [])
            )
        ):
            options.append(("resign", base))
        if held:
            options.append(("contribute", {**base, "resource": held}))
        if row["motion"]:
            if row["motion"]["can_vote"]:
                options.extend((action, base) for action in ("support", "oppose"))
        else:
            rules = ["majority" if row["rule"] == "unanimity" else "unanimity"]
            if row["leader"]:
                rules.append("recall")
            if row["levy"]:
                rules.append("repeal")
            options.append(("motion", {**base, "rule": rules}))
            options.append(("motion", {**base, "rule": ["elect"], "target": targets}))
            options.append(
                (
                    "motion",
                    {**base, "rule": ["levy"], "resource": ["food", "water", "wood"]},
                )
            )
            if funds and not row["grant"]:
                options.append(
                    (
                        "motion",
                        {
                            **base,
                            "rule": ["grant"],
                            "target": targets,
                            "resource": funds,
                        },
                    )
                )
        grant = row["grant"]
        if grant and grant["target"] in targets:
            options.append(
                (
                    "disburse",
                    {
                        **base,
                        "target": [grant["target"]],
                        "resource": [grant["resource"]],
                    },
                )
            )
        if row["leader"] == actor:
            free = [k for k in funds if row["treasury"][k] > int(row["reserved"] == k)]
            if free:
                options.append(
                    ("disburse", {**base, "target": targets, "resource": free})
                )
    return options
