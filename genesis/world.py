"""Serializable physical state and initial conditions."""

from random import Random
from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

Resource = Literal["food", "water", "wood"]
Amount = Annotated[int, Field(ge=0, le=10**9)]
Location = Annotated[str, Field(pattern=r"^[a-z][a-z0-9_-]{0,23}$")]


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, str_strip_whitespace=True)


class Site(Record):
    routes: list[Location] = Field(max_length=12)
    stock: dict[Resource, Amount]


class Experiment(Record):
    name: str = Field(min_length=1, max_length=120)
    hypothesis: str = Field(max_length=500)
    population: int = Field(ge=1, le=100)
    seed: int
    duration_hours: int = Field(ge=1, le=8760)
    model: str = Field(pattern=r"^[A-Za-z0-9._:/-]{1,100}$")
    assignments: dict[
        str, Annotated[str, Field(pattern=r"^[A-Za-z0-9._:/-]{1,100}$")]
    ] = Field(default_factory=dict)
    decision_interval: int = Field(ge=1, le=24)
    max_decisions: int = Field(ge=1, le=876000)
    timeout_seconds: int = Field(ge=1, le=600)
    sites: dict[Location, Site] = Field(min_length=1, max_length=64)
    record_responses: bool = False

    @model_validator(mode="after")
    def check_routes(self) -> Self:
        if set(self.assignments) - {f"a{i + 1:03}" for i in range(self.population)}:
            raise ValueError("Unknown agent assignment")
        for name, site in self.sites.items():
            if name in site.routes or set(site.routes) - self.sites.keys():
                raise ValueError("Routes must point to other existing sites")
        return self


class Agent(Record):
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
        self.memories = (self.memories + [event])[-6:]


class World(Record):
    tick: int = 0
    decisions: int = 0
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
    return World(
        sites={k: v.model_copy(deep=True) for k, v in config.sites.items()},
        agents=agents,
    )


def perceive(world: World, actor: str) -> dict:
    agent = world.agents[actor]
    return {
        "hour": world.tick,
        "id": actor,
        "self": agent.model_dump(),
        "needs_scale": "0 satisfied, 100 urgent. Consume one unit to reduce a need by 50.",
        "site": world.sites[agent.location].model_dump(),
        "peers": {
            k: a.name
            for k, a in sorted(world.agents.items())
            if k != actor and a.location == agent.location
        },
    }
