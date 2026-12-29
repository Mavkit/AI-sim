"""Replay committed decisions without contacting any provider."""

import json
from collections import deque

from .engine import advance
from .gateway import GatewayError
from .store import Store
from .world import Experiment, World, island


class Recorded:
    def __init__(self, events: list[dict]):
        self.queue = deque(e for e in events if e["source"] == "model")

    def decide(self, context: dict, schema: dict) -> tuple[str, dict]:
        if not self.queue or self.queue[0]["actor"] != context["id"]:
            raise RuntimeError("Recorded actor order differs")
        event = self.queue.popleft()
        usage = event["usage"]
        if event["outcome"] == "provider_error":
            exc = GatewayError(event["error"], usage["attempts"], usage["latency_ms"])
            exc.cost_micros = usage.get("cost_micros")
            exc.budget_blocked = usage.get("budget_blocked", False)
            raise exc
        raw = (
            json.loads(event["response_json"])
            if "response_json" in event
            else json.dumps(event["proposal"])
        )
        return raw, usage


def verify(
    db: Store, run_id: str, version: dict, *, through: int | None = None
) -> dict:
    spec, latest = db.load(run_id, through) if through is not None else db.load(run_id)
    if spec["version"] != version:
        raise ValueError("Replay requires the original runtime")
    config = Experiment.model_validate(spec["experiment"])
    world = island(config)
    checked = 0
    for tick, state, events in db.history(run_id, latest["tick"]):
        if tick != checked:
            raise RuntimeError("Missing checkpoint")
        actual = []
        if tick:
            recorded = Recorded(events)
            world, actual = advance(world, config, recorded)
            if recorded.queue:
                raise RuntimeError(f"Unconsumed decisions at hour {tick}")
        if World.model_validate(state) != world or actual != events:
            raise RuntimeError(f"Replay diverged at hour {tick}")
        checked += 1
    if checked != latest["tick"] + 1:
        raise RuntimeError("Incomplete history")
    return {"id": run_id, "verified_checkpoints": checked, "decisions": world.decisions}
