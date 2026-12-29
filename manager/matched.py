"""Read-only matched-agent estimates across two independently started study arms."""

from collections import Counter, defaultdict
from statistics import mean
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query

from genesis.__main__ import VERSION
from genesis.replay import verify
from genesis.store import Store
from genesis.world import Experiment

from .comparison import compare

router = APIRouter()
OUTCOMES = (
    "accepted",
    "inventory_change",
    "cooperation",
    "trades",
    "friends",
    "offices",
)
VARIABLES = {
    "study",
    "name",
    "hypothesis",
    "model",
    "model_digests",
    "assignments",
    "assignment_seed",
    "deadline",
}


def shared_events(events, config, state):
    """Replay verifies eligibility (age, passage, death) and exact routine turns.
    Separately check inference metadata, which Recorded passes through unchanged.
    """
    experiment = Experiment.model_validate(config)
    turns = Counter()
    for event in events:
        source = event.get("source")
        if source in ("model", "routine"):
            actor = event["actor"]
            model = experiment.model_for(actor)
            usage = event.get("usage") or {}
            pin = experiment.model_digests.get(model)
            if (
                event.get("model") != model
                or not pin
                or event.get("origin") != state["atlas"]["origins"].get(actor)
                or event["outcome"] == "provider_error"
                or (
                    source == "model"
                    and (usage.get("model") != model or usage.get("digest") != pin)
                )
            ):
                raise ValueError(
                    "Shared-world model attribution differs from the study record."
                )
            turns[actor] += 1
        yield event
    if turns != Counter({k: p["turns"] for k, p in state["agents"].items()}):
        raise ValueError("Incomplete eligible turn history.")


def audited(events, config, end):
    """Allow only one attributable decision per scheduled actor and hour."""
    actors = config["assignments"]
    pins = config["model_digests"]
    step = config["decision_interval"]
    counts = Counter()
    for event in events:
        if "source" not in event:
            raise ValueError("Missing event source.")
        if event["source"] in {"model", "routine"}:
            actor = event["actor"]
            model = actors.get(actor)
            usage = event.get("usage") or {}
            if (
                not model
                or event["source"] != "model"
                or event["outcome"] == "provider_error"
                or event["tick"] != 1 + counts[actor] * step
                or usage.get("model") != model
                or not pins.get(model)
                or usage.get("digest") != pins[model]
            ):
                raise ValueError(
                    "Turn schedule or model provenance differs from the study record."
                )
            counts[actor] += 1
        yield event
    rounds = len(range(1, end + 1, step))
    if counts != Counter(dict.fromkeys(actors, rounds)):
        raise ValueError("Missing decisions in the selected hours.")


def matched(db: Store, first: str, second: str, end: int) -> dict:
    if first == second:
        raise ValueError("Select two independent runs.")
    runs = [first, second]
    initial = []
    protocol = []
    configs = []
    for uid in runs:
        spec, world = db.load(uid, 0)
        config = spec.get("experiment", {})
        if not config.get("study") or spec.get("parent"):
            raise ValueError(
                "Use independently created international study runs. Forks share history."
            )
        if not config["study"].startswith(("international-v1/", "archipelago-")):
            raise ValueError("Study protocol is unsupported.")
        if set(config["assignments"]) != set(world["agents"]):
            raise ValueError("Missing agent assignments.")
        initial.append(world)
        configs.append(config)
        protocol.append(
            (spec["version"], {k: v for k, v in config.items() if k not in VARIABLES})
        )
    if protocol[0] != protocol[1] or initial[0] != initial[1]:
        raise ValueError(
            "Initial conditions, protocol or runtime differ. Match world seed, language, duration and settings."
        )
    left, right = [c["model_digests"] for c in configs]
    if any(left[k] != right[k] for k in left.keys() & right.keys()):
        raise ValueError("A shared model tag changed revision.")
    rows = []
    for uid, config, world in zip(runs, configs, initial, strict=True):
        _, state = db.load(uid, end)
        events = db.events(uid, through=end)
        if config.get("geography"):
            verify(db, uid, VERSION, through=end)
            decisions = shared_events(events, config, state)
        else:
            decisions = audited(events, config, end)
        summary = compare(config, world, state, decisions, 0)
        rows.append({person["actor"]: person for person in summary["people"]})
    transitions = defaultdict(list)
    for actor in sorted(initial[0]["agents"]):
        a, b = [row[actor] for row in rows]
        transitions[a["model"], b["model"]].append(
            {"actor": actor, "delta": {k: b[k] - a[k] for k in OUTCOMES}}
        )
    return {
        "runs": runs,
        "end": end,
        "version": protocol[0][0],
        "seed": configs[0]["seed"],
        "assignment_seeds": [c["assignment_seed"] for c in configs],
        "language": configs[0]["language"],
        "revisions": [left, right],
        "founders_only": bool(configs[0].get("geography")),
        "turns_per_actor": len(range(1, end + 1, configs[0]["decision_interval"])),
        "transitions": [
            {
                "from": source,
                "to": target,
                "n": len(people),
                "people": people,
                "mean_delta": {
                    k: round(mean(p["delta"][k] for p in people), 4) for k in OUTCOMES
                },
            }
            for (source, target), people in sorted(transitions.items())
        ],
    }


@router.get("/api/runs/{uid}/matched/{other}")
def paired(uid: UUID, other: UUID, end: int = Query(ge=1, le=87600)):
    from .trials import DSN

    try:
        with Store(DSN, readonly=True) as db:
            return matched(db, str(uid), str(other), end)
    except KeyError as exc:
        raise HTTPException(
            404, "Both studies must have reached the selected checkpoint."
        ) from exc
    except (RuntimeError, ValueError) as exc:
        raise HTTPException(422, str(exc)) from exc
