"""Reproduce a study prefix and export technical evidence without inference."""

from collections import Counter
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query

from genesis.__main__ import VERSION
from genesis.replay import verify
from genesis.store import Store
from genesis.world import Experiment

from .matched import audited, shared_events
from .studies import TEMPLATES

router = APIRouter()


def validate(db: Store, run: str, end: int) -> dict:
    spec, state = db.load(run, end)
    config = spec["experiment"]
    design = config.get("study") or ""
    shared = bool(config.get("geography"))
    if not shared and not design.startswith("international-v1/"):
        raise ValueError("Expected an international study.")
    assignments = config["assignments"]
    if shared:
        experiment = Experiment.model_validate(config)
        assignments = {k: experiment.model_for(k) for k in state["agents"]}
    if set(assignments) != set(state["agents"]):
        raise ValueError("Missing model assignments.")
    checked = verify(db, run, VERSION, through=end)
    expected = len(range(1, end + 1, config["decision_interval"]))
    if not shared and {a["turns"] for a in state["agents"].values()} != {expected}:
        raise ValueError("Unequal decision opportunities.")
    counts = Counter(assignments.values())
    totals = {k: Counter() for k in counts}
    actions = {k: Counter() for k in counts}
    rejections = {k: Counter() for k in counts}
    events = db.events(run, through=end)
    for event in (
        shared_events(events, config, state) if shared else audited(events, config, end)
    ):
        if (
            event["source"] == "conversation"
            and event.get("trigger") == "alongside"
            and event["outcome"] == "accepted"
        ):
            totals[assignments[event["actor"]]]["alongside"] += 1
        if event["source"] == "routine":
            totals[event["model"]]["routines"] += 1
        if event["source"] != "model":
            continue
        usage = event["usage"]
        name = usage["model"]
        stats = totals[name]
        stats["calls"] += 1
        stats["reply_turns"] += event.get("trigger") == "reply"
        stats["retries"] += usage.get("prior_failures", 0) + max(
            0, usage.get("attempts", 1) - 1
        )
        if event["outcome"] == "accepted":
            actions[name][event["proposal"]["action"]] += 1
        else:
            rejections[name][event["outcome"]] += 1
        for key in ("memory", "swap_used", "pressure", "latency_ms"):
            if usage.get(key) is not None:
                stats[key + "_n"] += 1
                stats[key + "_max"] = max(stats[key + "_max"], usage[key])
                stats[key + "_sum"] += usage[key]
    groups = []
    for name, n in sorted(counts.items()):
        stats = totals[name]
        score = spec.get("benchmarks", {}).get(name, {})
        digest = config["model_digests"][name]
        groups.append(
            {
                "model": name,
                "digest": digest,
                "population": n,
                "decisions": stats["calls"] + stats["routines"],
                "routine_turns": stats["routines"],
                "reply_turns": stats["reply_turns"],
                "messages_during_activity": stats["alongside"],
                "benchmark_matches": score.get("digest") == digest
                and score.get("trials", 0) >= 2
                and bool(score.get("accepted")),
                "accepted_actions": dict(sorted(actions[name].items())),
                "distinct_actions": len(actions[name]),
                "rejections": dict(sorted(rejections[name].items())),
                "retries": stats["retries"],
                "resident_samples": stats["memory_n"],
                "peak_resident_bytes": stats.get("memory_max"),
                "swap_samples": stats["swap_used_n"],
                "peak_host_swap_bytes": stats.get("swap_used_max"),
                "pressure_samples": stats["pressure_n"],
                "peak_pressure": stats.get("pressure_max"),
                "latency_samples": stats["latency_ms_n"],
                "mean_latency_ms": round(
                    stats["latency_ms_sum"] / stats["latency_ms_n"], 2
                )
                if stats["latency_ms_n"]
                else None,
            }
        )
    return {
        **checked,
        "end": end,
        "design": design,
        "reference_allocation": dict(Counter(config["assignments"].values()))
        == TEMPLATES.get(design.split("/")[-1], ("", {}))[1],
        "fork": bool(spec.get("parent")),
        "duration_reached": end == config["duration_hours"],
        "version": spec["version"],
        "world_seed": config["seed"],
        "assignment_seed": config["assignment_seed"],
        "turns_per_agent": None if shared else expected,
        "scheduled_rounds": expected,
        "eligible_turns": {k: a["turns"] for k, a in state["agents"].items()},
        "language": config["language"],
        "context_limit": config["context_limit"],
        "reasoning": config["reasoning"],
        "decision_interval": config["decision_interval"],
        "elapsed_seconds": round(db.elapsed(run, 0, end), 3),
        "groups": groups,
    }


@router.get("/api/runs/{uid}/validation")
def validation(uid: UUID, end: int = Query(ge=1, le=87600)):
    from .trials import DSN

    try:
        with Store(DSN, readonly=True) as db:
            return validate(db, str(uid), end)
    except KeyError as exc:
        raise HTTPException(404, "Study checkpoint unavailable.") from exc
    except (RuntimeError, ValueError) as exc:
        raise HTTPException(
            422, "Study failed replay, schedule or model identity checks."
        ) from exc
