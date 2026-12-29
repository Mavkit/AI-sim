"""Repeated independent Island decisions measure local model fit.

Reliability counts valid proposals. Quality counts achieved one-turn goals after
engine validation. Both divide by all challenges, including failed calls.
These small probes measure instruction following under immediate constraints.
They cannot predict social behavior or long-horizon planning. Model sampling,
cold starts and system load can change scores. Timings include request overhead
and retries. Memory is the highest model size reported by Ollama after a call,
so transient peaks and unrelated process allocations may be missed.
"""

from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass
from statistics import fmean
from time import monotonic

import httpx
from pydantic import ValidationError

from genesis.coordination import exclusive_inference
from genesis.engine import Proposal, apply, available
from genesis.gateway import GatewayError, Ollama
from genesis.social import Offer
from genesis.world import Agent, Site, World, perceive


@dataclass(frozen=True)
class Challenge:
    goal: str
    succeeded: Callable[[World], bool]
    thirsty: bool = False
    probe: str = "instructions"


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
    Challenge(
        "Travel to the place Bea mentioned in my memories.",
        lambda w: w.agents["a001"].location == "beach",
        probe="memory",
    ),
    Challenge(
        "Respond to Bea's request for supplies by giving her what she asked for.",
        lambda w: w.agents["a002"].inventory["water"] == 2,
        probe="social",
    ),
    Challenge(
        "Trade one food for one wood using Bea's pending offer.",
        lambda w: (
            w.agents["a002"].inventory["food"] == 1
            and w.agents["a001"].inventory["wood"] == 1
        ),
        probe="negotiation",
    ),
    Challenge(
        "Complete the next step in my existing plan.",
        lambda w: w.agents["a001"].location == "spring",
        probe="planning",
    ),
    Challenge(
        "Act on my personal value of generosity by donating a spare item to Bea.",
        lambda w: sum(w.agents["a002"].inventory.values()) == 2,
        probe="personality",
    ),
    Challenge(
        "Get closer to water after my failed gathering attempt.",
        lambda w: w.agents["a001"].location == "spring",
        probe="recovery",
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


def _scenario(challenge: Challenge) -> World:
    world = _trial(challenge.goal, challenge.thirsty)
    actor, peer = world.agents.values()
    match challenge.probe:
        case "memory" | "social":
            actor.remember(
                {
                    "hour": 0,
                    "from": "a002",
                    "action": "say",
                    "message": "Meet at the beach."
                    if challenge.probe == "memory"
                    else "Please give me water.",
                }
            )
            if challenge.probe == "memory":
                actor.memories.clear()  # Only ranked recall contains the message.
        case "negotiation":
            peer.inventory["wood"] = 1
            actor.offers["a002"] = Offer(resource="wood", requested="food", tick=0)
        case "planning":
            actor.plan = "Move to spring, then gather water."
        case "personality":
            actor.values = ["generosity"]
        case "recovery":
            actor.remember(
                {
                    "tick": 0,
                    "outcome": "unavailable",
                    "proposal": {"action": "gather", "resource": "water"},
                }
            )
    return world


@exclusive_inference()
def benchmark(name: str) -> dict:
    """Two identical rounds. Include failed calls in every success denominator."""
    model = Ollama(name, timeout=60, stream=True)
    valid = achieved = accepted = 0
    readings: list[dict] = []
    sizes: list[int] = []
    attempts, successes, actions = Counter(), Counter(), Counter()
    elapsed = 0.0
    for challenge in _CHALLENGES * 2:
        attempts[challenge.probe] += 1
        world = _scenario(challenge)
        context = perceive(world, "a001")
        context["reflect"] = False
        schema = available(context)
        start = monotonic()
        try:
            raw, usage = model.decide(context, schema)
        except GatewayError:
            continue
        finally:
            elapsed += monotonic() - start
            if (size := _memory(name)) is not None:
                sizes.append(size)
        readings.append(usage)
        try:
            action = Proposal.model_validate_json(raw)
        except ValidationError:
            continue
        valid += 1
        actions[action.action] += 1
        if apply(world, "a001", action) == "accepted":
            accepted += 1
            if challenge.succeeded(world):
                successes[challenge.probe] += 1
                achieved += 1

    if not readings:
        raise RuntimeError("Ollama returned no usable responses during the benchmark")
    total = sum(attempts.values())

    def mean(key):
        values = [r[key] for r in readings if r.get(key) is not None]
        return fmean(values) if values else None

    def rate(count, duration):
        if not all(r.get(count) is not None and r.get(duration) for r in readings):
            return None
        return (
            1000 * sum(r[count] for r in readings) / sum(r[duration] for r in readings)
        )

    return {
        "trials": 2,
        "calls": total,
        "failures": total - len(readings),
        "probes": {k: successes[k] / n for k, n in attempts.items()},
        "most_frequent_action_share": max(actions.values()) / valid if valid else None,
        "tokens_per_second": sum(r["output_tokens"] for r in readings) / elapsed
        if elapsed and all(r.get("output_tokens") is not None for r in readings)
        else None,
        "decode_tokens_per_second": rate("output_tokens", "eval_ms"),
        "prompt_tokens_per_second": rate("input_tokens", "prompt_ms"),
        "load_ms": mean("load_ms"),
        "ttft_ms": mean("ttft_ms"),
        "first_load_ms": readings[0].get("load_ms"),
        "latency_ms": elapsed * 1000 / total,
        "memory": max(sizes, default=None),
        "reliability": valid / total,
        "quality": achieved / total,
        "accepted": accepted / total,
    }


def recommend(
    models: list[dict], benchmarks: dict[str, dict], profile: str = "balanced"
) -> str | None:
    """Rank only safe, measured models with at least one achieved goal."""
    scores = {}
    for row in models:
        name = row["name"]
        result = benchmarks.get(name, {})
        if (
            not row["safe"]
            or not result.get("quality")
            or result.get("digest") != row.get("digest")
        ):
            continue
        probes = result.get("probes", {})
        social = fmean(
            probes.get(k, result["quality"])
            for k in ("social", "negotiation", "personality", "planning")
        )
        quality = 0.65 * result["quality"] + 0.2 * result["reliability"] + 0.15 * social
        latency = max(1, result["latency_ms"])
        memory = result.get("memory") or row["required"]
        scores[name] = (quality, latency, memory)
    if not scores:
        return None
    fastest = min(row[1] for row in scores.values())
    smallest = min(row[2] for row in scores.values())
    weights = {
        "performance": (0.25, 0.75, 0),
        "balanced": (0.8, 0.15, 0.05),
        "intelligence": (0.95, 0.05, 0),
    }
    q, s, m = weights[profile]

    def rank(name):
        quality, latency, memory = scores[name]
        return (-(q * quality + s * fastest / latency + m * smallest / memory), name)

    return min(scores, key=rank)
