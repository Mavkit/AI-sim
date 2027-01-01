"""Serializable physical state and initial conditions."""

import json
from copy import deepcopy
from random import Random
from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from . import (
    agency,
    commons,
    community,
    dialogue,
    enterprise,
    generations,
    governance,
    market,
    social,
    survival,
)
from .commons import Storehouse
from .memory import Memory

Resource = Literal["food", "water", "wood"]
Amount = Annotated[int, Field(ge=0, le=10**9)]
Location = Annotated[str, Field(pattern=r"^[a-z][a-z0-9_-]{0,23}$")]


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, str_strip_whitespace=True)


class Site(Record):
    routes: list[Location] = Field(max_length=12)
    stock: dict[Resource, Amount]


Short = Annotated[str, Field(min_length=1, max_length=100, pattern=r"^[^\x00-\x1f]+$")]


class Profile(Record):
    background: Short | None = None
    values: list[Short] | None = Field(default=None, min_length=1, max_length=3)
    ambition: Short | None = None
    goal: Short | None = None
    traits: dict[
        Annotated[str, Field(pattern="^[a-z_]{1,24}$")],
        Annotated[float, Field(ge=0, le=1)],
    ] = Field(default_factory=dict, max_length=13)


class StockChange(Record):
    location: Location
    resource: Resource
    quantity: Amount


class Intervention(StockChange):
    tick: int = Field(ge=1, le=87600)


class Connection(Record):
    tick: int = Field(ge=1, le=8760)
    left: Location
    right: Location


class InitialEnterprise(Record):
    founder: str
    title: Short = Field(max_length=40)
    members: list[str] = Field(min_length=2, max_length=100)
    location: Location
    leader: str
    treasury: dict[Resource, Amount]


class Capability(Record):
    effort: int = Field(ge=1, le=20)
    materials: dict[
        Literal["food", "water", "wood", "mineral"], Annotated[int, Field(ge=1, le=20)]
    ] = Field(default_factory=lambda: {"wood": 1}, min_length=1)
    skill: (
        Literal["fishing", "carpentry", "foraging", "farming", "navigation"] | None
    ) = None


class Geography(Record):
    distance: int = Field(default=8, ge=1, le=240)
    area: int = Field(default=10, ge=1, le=100)
    resources: int = Field(default=100, ge=0, le=10000)
    climate: Literal["mild", "rough", "dry"] = "mild"
    growth: bool = False
    limit: int = Field(default=150, ge=2, le=500)
    descent: Literal["initiator", "partner", "random"] = "initiator"
    aging_days: int = Field(default=365, ge=1, le=365)
    lifespan: int = Field(default=85, ge=69, le=120)
    capabilities: dict[
        Annotated[str, Field(pattern=r"^[a-z][a-z -]{0,23}$")],
        Annotated[int, Field(ge=1, le=20)] | Capability,
    ] = Field(
        default_factory=lambda: dict.fromkeys(
            [
                "water transport",
                "navigation",
                "agriculture",
                "toolmaking",
                "construction",
                "preservation",
                "energy",
                "communication",
                "storage",
                "manufacturing",
                "defense",
            ],
            2,
        ),
        max_length=50,
    )


class Experiment(Record):
    geography: Geography | None = None
    origins: dict[str, str] = Field(default_factory=dict)

    def model_for(self, actor):
        if self.geography and actor not in self.assignments:
            actor = f"a{(int(actor[1:]) - 1) % self.population + 1:03}"
        return self.assignments.get(actor, self.model)

    study: Short | None = None
    assignment_seed: int | None = None
    concurrency: int = Field(default=1, ge=1, le=4)
    keep_alive_seconds: int = Field(default=300, ge=0, le=3600)
    context_limit: int = Field(default=4096, ge=1024, le=32768)
    memory_limit_gib: int | None = Field(default=None, ge=1, le=1024)
    reasoning: Literal["off", "low", "medium", "high"] = "off"
    language: str = Field(
        default="English", pattern=r"^[A-Za-zÀ-ž][A-Za-zÀ-ž -]{0,39}$"
    )
    model_digests: dict[str, str] = Field(default_factory=dict)
    observer_model: Short | None = None
    deadline: int | None = Field(default=None, ge=1)

    setting: Short | None = None
    decision_style: Literal["standard", "menu"] = "standard"
    placements: dict[str, Location] = Field(default_factory=dict)
    endowments: dict[str, dict[Resource, Amount]] = Field(default_factory=dict)
    connections: list[Connection] = Field(default_factory=list, max_length=100)
    enterprises: list[InitialEnterprise] = Field(default_factory=list, max_length=100)
    institutions: bool = False
    interventions: list[Intervention] = Field(default_factory=list, max_length=100)

    storehouses: bool = False
    profiles: dict[str, Profile] = Field(default_factory=dict)
    reflection_interval: int = Field(default=4, ge=1, le=100)
    recall_limit: int = Field(default=4, ge=1, le=6)
    react_to_messages: bool = True
    max_cost_micros: int | None = Field(default=None, ge=1, le=10**12)
    max_tokens: int | None = Field(default=None, ge=4096)

    name: str = Field(min_length=1, max_length=120)
    hypothesis: str = Field(max_length=500)
    population: int = Field(ge=1, le=100)
    seed: int
    duration_hours: int = Field(ge=1, le=87600)
    model: str = Field(pattern=r"^[A-Za-z0-9._:/-]{1,100}$")
    assignments: dict[
        str, Annotated[str, Field(pattern=r"^[A-Za-z0-9._:/-]{1,100}$")]
    ] = Field(default_factory=dict)
    decision_interval: int = Field(ge=1, le=24)
    max_decisions: int = Field(ge=1, le=43800000)
    timeout_seconds: int = Field(ge=1, le=600)
    sites: dict[Location, Site] = Field(min_length=1, max_length=64)
    record_responses: bool = False

    @model_validator(mode="after")
    def check_routes(self) -> Self:
        if (
            self.study == generations.EXTENDED
            and self.duration_hours != generations.EXTENDED_HOURS
        ):
            raise ValueError("006E runs for 200 biological years")
        if self.study in generations.AGENCY_STUDIES and (
            self.duration_hours != agency.HOURS
            or self.decision_interval != agency.INTERVAL
        ):
            raise ValueError(
                "006F through 006N run for 24,000 hours with four-hour rounds"
            )
        if self.study in generations.STUDIES.values() and (
            not self.geography
            or not self.geography.growth
            or self.geography.aging_days
            != (agency.DAYS if self.study in generations.AGENCY_STUDIES else 1)
        ):
            raise ValueError(
                "Generations studies require growth and their preset aging rate"
            )
        if self.study in {
            community.DESIGN,
            survival.DESIGN,
            *generations.STUDIES.values(),
        } and not (
            self.geography
            and self.react_to_messages
            and self.record_responses
            and self.decision_style == "standard"
        ):
            raise ValueError(
                "006B through 006N require a recorded shared world with social reactions"
            )
        if self.geography:
            if (
                self.study
                not in {
                    "archipelago-v1/006",
                    "archipelago-v2/006",
                    community.DESIGN,
                    survival.DESIGN,
                    *generations.STUDIES.values(),
                }
                or self.origins.keys() != self.assignments.keys()
                or len(self.origins) != self.population
                or self.geography.limit < self.population
                or self.connections
            ):
                raise ValueError("Invalid shared world configuration")
        elif self.duration_hours > 8760 or self.max_decisions > 876000:
            raise ValueError("Island trial limit exceeded")
        if (
            set(self.assignments)
            | set(self.profiles)
            | set(self.placements)
            | set(self.endowments)
        ) - {f"a{i + 1:03}" for i in range(self.population)}:
            raise ValueError("Unknown agent assignment or profile")
        if set(self.placements.values()) - self.sites.keys():
            raise ValueError("Unknown starting location")
        founders = set()
        for firm in self.enterprises:
            if (
                not self.institutions
                or firm.founder in founders
                or len(set(firm.members)) != len(firm.members)
                or not {firm.founder, firm.leader} <= set(firm.members)
                or any(
                    self.placements.get(member) != firm.location
                    for member in firm.members
                )
            ):
                raise ValueError(
                    "Require enabled institutions and distinct, colocated founders and members including the leader"
                )
            founders.add(firm.founder)
        routes = {k: set(v.routes) for k, v in self.sites.items()}
        for link in self.connections:
            if link.tick > self.duration_hours or link.left == link.right:
                raise ValueError("Invalid opening hour or crossing")
            for origin, dest in [(link.left, link.right), (link.right, link.left)]:
                if (
                    origin not in routes
                    or dest in routes[origin]
                    or len(routes[origin]) >= 12
                ):
                    raise ValueError(
                        "Require a new route between known sites with available capacity"
                    )
                routes[origin].add(dest)
        hours = set()
        for event in self.interventions:
            if (
                event.tick in hours
                or event.tick > self.duration_hours
                or event.location not in self.sites
            ):
                raise ValueError(
                    "Require one intervention per hour at a known site within duration"
                )
            hours.add(event.tick)
        for name, site in self.sites.items():
            if name in site.routes or set(site.routes) - self.sites.keys():
                raise ValueError("Routes must point to other existing sites")
        return self


class Agent(Record):
    invitations: dict[str, social.Invitation] = Field(default_factory=dict)
    pacts: dict[str, dict[social.Pact, str]] = Field(default_factory=dict)
    background: str = ""
    values: list[str] = Field(default_factory=list)
    ambition: str = ""
    plan: str = ""
    reflections: list[str] = Field(default_factory=list)
    memory: Memory = Field(default_factory=Memory)
    bonds: dict[str, social.Bond] = Field(default_factory=dict)
    offers: dict[str, social.Offer] = Field(default_factory=dict)
    turns: int = 0
    notified: bool = False
    routine: Resource | None = None
    frustration: int = 0

    name: str
    age: int
    skill: str
    traits: dict[str, float]
    goal: str
    location: str
    inventory: dict[Resource, int]
    needs: dict[str, int]
    memories: list[dict] = Field(default_factory=list)
    contacts: dict[str, int] = Field(default_factory=dict)

    def remember(self, event: dict) -> None:
        self.memory.record(event, max([self.frustration, *self.needs.values()]))
        if "from" in event:
            self.notified = True
        self.memories = (self.memories + [event])[-6:]


class World(Record):
    atlas: dict = Field(default_factory=dict)
    voluntary_pacts: bool = False
    setting: Short | None = None
    decision_style: Literal["standard", "menu"] = "standard"
    institutions: bool = False
    orders: dict[str, enterprise.Order] = Field(default_factory=dict)
    contracts: dict[str, market.Contract] = Field(default_factory=dict)
    organizations: dict[str, governance.Organization] = Field(default_factory=dict)
    storehouses: bool = False
    commons: dict[Location, Storehouse] = Field(default_factory=dict)
    tick: int = 0
    decisions: int = 0
    tokens: int = 0
    cost_micros: int = 0
    budget_blocked: bool = False
    sites: dict[str, Site]
    agents: dict[str, Agent]


def island(config: Experiment) -> World:
    rng = Random(config.seed)
    names = [
        "Ari",
        "Bea",
        "Cai",
        "Dara",
        "Eli",
        "Fen",
        "Gia",
        "Hugo",
        "Inez",
        "Jin",
        "Kai",
        "Luz",
        "Mira",
        "Nico",
        "Opal",
        "Paz",
        "Quinn",
        "Rae",
        "Sam",
        "Tao",
    ]
    skills = ["fishing", "carpentry", "foraging", "farming", "navigation"]
    sites = sorted(config.sites)
    agents = {}
    for i in range(config.population):
        agents[f"a{i + 1:03}"] = Agent(
            name=names[i % 20] + (f" {i // 20 + 1}" if i >= 20 else ""),
            age=rng.randint(18, 68),
            skill=rng.choice(skills),
            traits={
                k: round(rng.random(), 2)
                for k in ("curiosity", "trust", "ambition", "empathy")
            },
            goal=rng.choice(
                [
                    "Secure supplies",
                    "Explore nearby land",
                    "Build a support network",
                    "Find a place to settle",
                ]
            ),
            location=rng.choice(sites),
            inventory={"food": 2, "water": 2, "wood": 0},
            needs={"food": 0, "water": 0},
        )
    for actor, agent in agents.items():
        personal = Random(f"{config.seed}:{actor}")
        if config.study:
            agent.location = "beach" if "beach" in config.sites else sites[0]
        agent.background = f"Worked in {agent.skill} before reaching the island"
        agent.values = personal.sample(
            ["fairness", "independence", "security", "loyalty", "discovery"], 2
        )
        agent.ambition = personal.choice(
            [
                "Become self-sufficient",
                "Build a lasting community",
                "Understand the island",
                "Master a new craft",
            ]
        )
        agent.traits.update(
            {
                key: round(personal.random(), 2)
                for key in (
                    "extraversion",
                    "risk_tolerance",
                    "agreeableness",
                    "conscientiousness",
                    "openness",
                    "emotional_stability",
                    "cooperativeness",
                    "competitiveness",
                    "leadership",
                )
            }
        )
        if actor in config.placements:
            agent.location = config.placements[actor]
        agent.inventory.update(config.endowments.get(actor, {}))
        if config.setting:
            agent.background = f"Worked in {agent.skill} before arriving"
            agent.ambition = agent.ambition.replace("the island", "the settlement")
        if profile := config.profiles.get(actor):
            agent.traits.update(profile.traits)
            agent = agent.model_copy(
                update=profile.model_dump(exclude_none=True, exclude={"traits"})
            )
            agents[actor] = agent
    world = World(
        voluntary_pacts=bool(config.study),
        setting=config.setting,
        decision_style=config.decision_style,
        organizations={
            f.founder: governance.Organization(
                title=f.title,
                kind="enterprise",
                rule="majority",
                location=f.location,
                proposed_at=0,
                ratified_at=0,
                members=f.members,
                leader=f.leader,
                treasury={"food": 0, "water": 0, "wood": 0, **f.treasury},
            )
            for f in config.enterprises
        },
        institutions=config.institutions,
        storehouses=config.storehouses,
        sites={k: v.model_copy(deep=True) for k, v in config.sites.items()},
        agents=agents,
    )

    if config.geography:
        from .archipelago import initialize

        initialize(world, config)
    return world


def perceive(world: World, actor: str, limit: int = 4) -> dict:
    agent = world.agents[actor]
    peers = {
        k: a.name
        for k, a in sorted(world.agents.items())
        if k != actor and a.location == agent.location
    }
    # Rotate the visible group in crowds so every peer can eventually be seen.
    ids = sorted(peers)
    if len(ids) > 12:
        offset = (agent.turns * 12) % len(ids)
        ids = (ids[offset:] + ids[:offset])[:12]
    if "community" in world.atlas:
        life = world.atlas["community"][actor]
        # Never rotate away a nearby recent sender. Keep other slots rotating.
        senders = community.replies(world, actor, world.tick)
        known = sorted(
            (p for p in life["acquaintances"] if p in peers),
            key=lambda p: (-life["acquaintances"][p], p),
        )
        if "generations" in world.atlas:
            family = [
                p
                for p in sorted(peers)
                if "family" in agent.pacts.get(p, {})
                or p in agent.invitations
                or p in world.atlas["generations"]["children"][actor]
                or sorted([p, actor]) in world.atlas["disputes"]
            ]
            if world.atlas.get("explicit_resources"):
                # Keep dependents and current invitations visible even in a crowd.
                ties = world.atlas["generations"]["relationships"][actor]["ties"]
                priority = [
                    p
                    for p in family
                    if (
                        p in world.atlas["generations"]["children"][actor]
                        and world.agents[p].age < 18
                    )
                    or "family" in agent.pacts.get(p, {})
                    or (
                        p in agent.invitations
                        and world.tick - agent.invitations[p].tick < social.OFFER_HOURS
                    )
                ]
                senders = list(dict.fromkeys(senders + priority))
                known.sort(key=lambda p: -ties.get(p, 0))
            known = list(dict.fromkeys(family + known))
        ids = list(dict.fromkeys(senders + known[:3] + ids))[: max(12, len(senders))]
    identity = agent.model_dump(
        exclude={
            "bonds",
            "pacts",
            "invitations",
            "offers",
            "memory",
            "contacts",
            "memories",
            "reflections",
            "routine",
            "notified",
        }
    )
    identity["recent"] = deepcopy(agent.memories[-2:])
    identity["reflections"] = agent.reflections[-2:]
    recalled = agent.memory.recall(world.tick, agent.goal, agent.location, ids, limit)
    context = {
        "hour": world.tick,
        "id": actor,
        "self": identity,
        "needs_scale": "0 satisfied, 100 urgent. Consume one unit to reduce a need by 50.",
        "site": world.sites[agent.location].model_dump(),
        "peers": {k: peers[k] for k in ids},
        "social": social.view(agent, ids, world.tick),
        "recall": recalled,
    }
    if world.atlas:
        from .archipelago import observe

        context["local"] = observe(world, actor, ids)
    if "community" in world.atlas:
        context["social_life"] = community.view(world, actor, ids)
        if "dialogue" in world.atlas:
            discussion = dialogue.view(world, actor, ids)
            context["discussion"] = discussion
            # Preserve overflow from a crowded inbox without repeating quotes.
            quoted = {(n["speaker"], n["hour"]) for n in discussion["recent"]}
            life = context["social_life"]
            life["recent_messages"] = [
                n
                for n in life["recent_messages"]
                if (n["from"], n["hour"]) not in quoted
            ]
    if "survival" in world.atlas:
        context["survival"] = survival.observe(world, actor)
        if "generations" in world.atlas:
            context["family"] = generations.view(world, actor, ids)
        context["needs_scale"] = (
            "0 satisfied, 100 critical. Eat and drink automatically from inventory at 50."
        )
    if "agency" in world.atlas:
        context["personal"] = agency.view(world, actor, context)
    if world.voluntary_pacts:
        context["pacts"] = social.pact_view(agent, ids, world.tick)
    if world.setting:
        context["setting"] = world.setting
    if world.decision_style == "menu":
        context["decision_style"] = "menu"
    if world.institutions:
        context["enterprise_orders"] = enterprise.view(world, actor)
        context["contracts"] = market.view(world, actor)
        context["contract_terms"] = (
            "Post list_goods for sale, lend for collateral, post_job for harvest. Escrow one resource for 24h. Requested is payment, collateral or harvest. Buy, borrow, work or repay by issuer ID at that site. Repay in 48h or lose collateral."
        )
        context["organizations"] = governance.view(world, actor)
        context["local_levies"] = governance.levies(world, actor)
        context["can_found"] = actor not in world.organizations
        context["charter_rules"] = (
            "You may found a club, enterprise or council at this site. Another adult must enlist to ratify. Membership is optional. Motion proposes a rule; support or oppose votes. Levy transfers a matching gathered unit. Leaders can spend treasury funds."
        )
    if world.storehouses:
        context["storehouse"] = commons.view(world, actor)
    for entries, index in (
        (recalled["episodes"], -1),
        (recalled["observations"], -1),
        (identity["reflections"], 0),
        (identity["recent"], 0),
    ):
        while entries and len(json.dumps(context, ensure_ascii=False).encode()) > 5400:
            entries.pop(index)
    return context
