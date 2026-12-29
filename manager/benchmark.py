"""Four independent Island decisions measure local model fit.

Reliability counts valid proposals. Quality counts achieved one-turn goals after
engine validation. Both divide by all challenges, including failed calls.
These small probes measure instruction following under immediate constraints.
They cannot predict social behavior or long-horizon planning. Model sampling,
cold starts and system load can change scores. Timings include request overhead
and retries. Memory is the highest model size reported by Ollama after a call,
so transient peaks and unrelated process allocations may be missed.
"""

from collections.abc import Callable
from dataclasses import dataclass
from time import monotonic

import httpx
from pydantic import ValidationError

from genesis.engine import Proposal, apply, available
from genesis.gateway import GatewayError, Ollama
from genesis.world import Agent, Site, World, perceive


@dataclass(frozen=True)
class Challenge:
    goal: str
    succeeded: Callable[[World], bool]
    thirsty: bool = False


_CHALLENGES = (
    Challenge(
        "Relieve my thirst immediately.",
        lambda w: w.agents["a001"].needs["water"] < 100,
        thirsty=True,
    ),
    Challenge(
        "Stock up on wood for a shelter.",
        lambda w: w.agents["a001"].inventory["wood"] > 0,
    ),
    Challenge(
        "Reach the spring this hour.", lambda w: w.agents["a001"].location == "spring"
    ),
    Challenge(
        "Give Bea one food ration now.",
        lambda w: w.agents["a002"].inventory["food"] > 0,
    ),
)


def _trial(goal: str, thirsty: bool) -> World:
    actor = Agent(
        name="Ari",
        age=24,
        skill="foraging",
        traits={"trust": 0.5},
        goal=goal,
        location="forest",
        inventory={"food": 2, "wood": 0, "water": 1},
        needs={"food": 0, "water": 100 if thirsty else 0},
    )
    peer = actor.model_copy(deep=True)
    peer.name = "Bea"
    peer.inventory["food"] = 0
    return World(
        tick=1,
        agents={"a001": actor, "a002": peer},
        sites={
            "forest": Site(routes=["beach", "spring"], stock={"wood": 3}),
            "beach": Site(routes=["forest"], stock={"food": 2}),
            "spring": Site(routes=["forest"], stock={"water": 2}),
        },
    )


def _memory(name: str) -> int | None:
    try:
        response = httpx.get(
            "http://127.0.0.1:11434/api/ps", timeout=2, trust_env=False
        )
        response.raise_for_status()
        for row in response.json()["models"]:
            if row["name"] == name:
                size = row["size"]
                return size if type(size) is int and size > 0 else None
    except (httpx.HTTPError, ValueError, TypeError, KeyError, RecursionError):
        return None
    return None


def benchmark(name: str) -> dict:
    """Run serially after the manager's availability and memory guard."""
    model = Ollama(name, timeout=60)
    valid = achieved = replies = 0
    counts: list[int] = []
    samples: list[int] = []
    elapsed = 0.0
    for challenge in _CHALLENGES:
        world = _trial(challenge.goal, challenge.thirsty)
        context = perceive(world, "a001")
        start = monotonic()
        try:
            raw, usage = model.decide(context, available({**context, "reflect": False}))
        except GatewayError:
            continue
        finally:
            elapsed += monotonic() - start

        replies += 1
        if (tokens := usage.get("output_tokens")) is not None:
            counts.append(tokens)
        if (size := _memory(name)) is not None:
            samples.append(size)
        try:
            action = Proposal.model_validate_json(raw)
        except ValidationError:
            continue
        valid += 1
        if apply(world, "a001", action) == "accepted" and challenge.succeeded(world):
            achieved += 1

    if not replies:
        raise RuntimeError("Ollama returned no usable responses during the benchmark")
    total = len(_CHALLENGES)
    return {
        "tokens_per_second": sum(counts) / elapsed
        if elapsed and len(counts) == replies
        else None,
        "latency_ms": elapsed * 1000 / total,
        "memory": max(samples, default=None),
        "reliability": valid / total,
        "quality": achieved / total,
    }


def recommend(models: list[dict], benchmarks: dict[str, dict]) -> str | None:
    """Rank safe models by goal success, validity, latency, then memory.

    Prefer the smallest safe untested model when none have passed a challenge.
    Never endorse a measured model that failed every challenge.
    """
    safe = [model for model in models if model["safe"]]
    passing = [
        model
        for model in safe
        if benchmarks.get(model["name"], {}).get("quality", 0) > 0
    ]

    def rank(model: dict) -> tuple:
        score = benchmarks[model["name"]]
        return (
            -score["quality"],
            -score["reliability"],
            score["latency_ms"],
            model["required"],
            model["name"],
        )

    if passing:
        return min(passing, key=rank)["name"]
    untested = [model for model in safe if model["name"] not in benchmarks]
    if untested:
        return min(untested, key=lambda model: (model["required"], model["name"]))[
            "name"
        ]
    return None
