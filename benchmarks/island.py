"""Measure the local engine and JSON snapshot path with a mock provider."""

import argparse
import json
import platform
from pathlib import Path
from statistics import median
from time import perf_counter

from genesis.engine import advance
from genesis.world import Experiment, World, island


class SocialLoad:
    def decide(self, context: dict, schema: dict) -> tuple[str, dict]:
        peers = list(context["peers"])
        proposal = {"action": "rest", "summary": "No contact"}
        if peers:
            proposal = {
                "action": "say",
                "summary": "Contact",
                "target": peers[context["hour"] % len(peers)],
                "message": f"Checking in at hour {context['hour']}",
                "attitude": "neutral",
            }
        return json.dumps(proposal), {}


def trial(population: int, hours: int) -> dict:
    config = Experiment.model_validate_json(
        (Path(__file__).parents[1] / "experiments/island.json").read_text()
    )
    config.population = population
    config.decision_interval = 1
    config.max_decisions = population * hours
    config.duration_hours = hours
    world = island(config)
    model = SocialLoad()
    peak = total = accepted = 0
    started = perf_counter()
    for _ in range(hours):
        world, events = advance(world, config, model)
        accepted += sum(e["outcome"] == "accepted" for e in events)
        raw = world.model_dump_json()
        size = len(raw.encode())
        peak = max(peak, size)
        total += size
        if world.tick % 24 == 0:
            restored = World.model_validate_json(raw)
            if restored != world:
                raise ValueError("Checkpoint round-trip diverged")
            world = restored
    elapsed = perf_counter() - started
    if accepted != population * hours:
        raise ValueError("Unexpected rejected or missing actions")
    return {
        "population": population,
        "hours": hours,
        "decisions": accepted,
        "seconds": elapsed,
        "peak_snapshot_bytes": peak,
        "total_snapshot_bytes": total,
    }


def measure(hours: int, repeats: int) -> list[dict]:
    results = []
    for n in (5, 20, 50, 100):
        samples = [trial(n, hours) for _ in range(repeats)]
        durations = [s["seconds"] for s in samples]
        results.append(
            {**samples[0], "seconds": median(durations), "samples": durations}
        )
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--hours", type=int, default=24)
    parser.add_argument("--repeats", type=int, default=3)
    args = parser.parse_args()
    if not 1 <= args.hours <= 8760 or not 1 <= args.repeats <= 20:
        parser.error("Choose 1–8760 hours and 1–20 repetitions")
    print(
        json.dumps(
            {
                "python": platform.python_version(),
                "machine": platform.machine(),
                "results": measure(args.hours, args.repeats),
            },
            indent=2,
        )
    )
