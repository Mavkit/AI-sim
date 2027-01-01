"""Read-only matched-agent estimates across two independently started study arms."""

from collections import Counter, defaultdict
from statistics import mean
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query

from genesis import agency, ecology
from genesis.__main__ import VERSION
from genesis.community import DESIGN
from genesis.generations import DESIGN as GENERATIONS
from genesis.generations import EXTENDED, EXTENDED_HOURS
from genesis.replay import verify
from genesis.store import Store
from genesis.survival import DESIGN as SURVIVAL
from genesis.world import Experiment, island

from .comparison import compare
from .registry import GRANITE
from .studies import Study, allocations

router = APIRouter()
OUTCOMES = (
    "deaths",
    "children",
    "contests",
    "conflict_deaths",
    "messages",
    "reply_turns",
    "designs",
    "assistance",
    "departures",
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
    designs = {c["study"] for c in configs}
    social_pair = len(designs) == 2 and designs <= {
        "archipelago-v2/006",
        DESIGN,
        SURVIVAL,
        GENERATIONS,
    }
    extended_pair = designs == {GENERATIONS, EXTENDED}
    agency_pair = designs == {EXTENDED, agency.DESIGN}
    ecology_pair = designs == {agency.DESIGN, ecology.DESIGN}
    mixed_pair = designs == {ecology.DESIGN, ecology.MIXED}
    learning_pair = designs == {ecology.MIXED, ecology.LEARNING}
    scarcity_pair = designs == {ecology.LEARNING, ecology.SCARCITY}
    resource_pair = designs == {ecology.SCARCITY, ecology.EXPLICIT}
    legacy_pair = designs == ecology.CIVIC_STUDIES
    civic_pair = designs == {ecology.AID, ecology.CIVIC}
    aid_pair = designs == {ecology.EXPLICIT, ecology.AID}
    if (
        extended_pair
        or agency_pair
        or ecology_pair
        or mixed_pair
        or learning_pair
        or scarcity_pair
        or resource_pair
        or aid_pair
        or civic_pair
        or legacy_pair
    ):
        # Compare equal prefixes, retaining the complete model, world and budget checks.
        for config, start in zip(configs, initial, strict=True):
            if start != island(Experiment.model_validate(config)).model_dump(
                mode="json"
            ):
                raise ValueError("Unexpected founder or treatment settings.")
        original = protocol
        for c in configs:
            hours = {
                GENERATIONS: 168,
                EXTENDED: EXTENDED_HOURS,
                agency.DESIGN: agency.HOURS,
                ecology.DESIGN: agency.HOURS,
                ecology.MIXED: agency.HOURS,
                ecology.LEARNING: agency.HOURS,
                ecology.SCARCITY: agency.HOURS,
                ecology.EXPLICIT: agency.HOURS,
                ecology.AID: agency.HOURS,
                ecology.CIVIC: agency.HOURS,
                ecology.LEGACY: agency.HOURS,
            }[c["study"]]
            if (
                c["duration_hours"] != hours
                or c["max_decisions"] != hours * c["geography"]["limit"]
            ):
                raise ValueError(
                    "Unexpected duration or decision budget for the selected presets."
                )
            if end > hours and legacy_pair:
                raise ValueError("Compare 006M and 006N through hour 24000 or earlier.")
            if end > hours and civic_pair:
                raise ValueError("Compare 006L and 006M through hour 24000 or earlier.")
            if end > hours and aid_pair:
                raise ValueError("Compare 006K and 006L through hour 24000 or earlier.")
            if end > hours and resource_pair:
                raise ValueError("Compare 006J and 006K through hour 24000 or earlier.")
            if end > hours and scarcity_pair:
                raise ValueError("Compare 006I and 006J through hour 24000 or earlier.")
            if end > hours and learning_pair:
                raise ValueError("Compare 006H and 006I through hour 24000 or earlier.")
            if end > hours and mixed_pair:
                raise ValueError("Compare 006G and 006H through hour 24000 or earlier.")
            if end > hours and ecology_pair:
                raise ValueError("Compare 006F and 006G through hour 24000 or earlier.")
            if end > hours and agency_pair:
                raise ValueError("Compare 006E and 006F through hour 800 or earlier.")
            if end > hours:
                raise ValueError("Compare 006D and 006E through hour 168 or earlier.")
        protocol = [
            (
                version,
                {
                    k: v
                    for k, v in c.items()
                    if k not in {"name", "study", "duration_hours", "max_decisions"}
                },
            )
            for (version, _), c in zip(original, configs, strict=True)
        ]
        if mixed_pair or aid_pair or civic_pair or legacy_pair:
            for (_, settings), config in zip(protocol, configs, strict=True):
                template = config["study"].split("/")[-1]
                (expected,) = allocations(
                    Study(template=template, assignment_seed=config["assignment_seed"])
                )
                if (
                    settings.pop("assignments") != expected
                    or not set(expected.values()) <= settings["model_digests"].keys()
                ):
                    raise ValueError(
                        "Use the original 006M and 006N founder assignments and model versions."
                        if legacy_pair
                        else "Use the original 006L and 006M founder assignments and model versions."
                        if civic_pair
                        else "Use the original 006K and 006L founder assignments and model versions."
                        if aid_pair
                        else "Use the original 006G and mixed 006H founder assignments and model versions."
                    )
                settings.pop("hypothesis", None)
                if (aid_pair or civic_pair or legacy_pair) and settings.pop(
                    "model"
                ) != expected["a001"]:
                    raise ValueError("Unexpected default model.")
                if template == "006H" and config.get("observer_model") != GRANITE:
                    settings["model_digests"] = {
                        k: v
                        for k, v in settings["model_digests"].items()
                        if k != GRANITE
                    }
        if ecology_pair or learning_pair or scarcity_pair or resource_pair:
            for _, settings in protocol:
                settings.pop("hypothesis", None)
        if agency_pair:
            for _, settings in protocol:
                settings.pop("hypothesis", None)
                settings["geography"] = {
                    k: v for k, v in settings["geography"].items() if k != "aging_days"
                }
    if social_pair:
        # Validate both against canonical founders, including the treatment traits.
        varying = {"study", "name", "hypothesis", "deadline", "react_to_messages"}
        protocol = [
            (version, {k: v for k, v in c.items() if k not in varying})
            for (version, _), c in zip(protocol, configs, strict=True)
        ]
        if GENERATIONS in designs:
            for (_, settings), config in zip(protocol, configs, strict=True):
                growth = config["study"] == GENERATIONS
                geo = settings["geography"].copy()
                if geo.pop("growth") != growth or geo.pop("aging_days") != (
                    1 if growth else 365
                ):
                    raise ValueError("Use the matched growth and aging presets.")
                settings["geography"] = geo
        for config, start in zip(configs, initial, strict=True):
            if config["react_to_messages"] != (
                config["study"] in {DESIGN, SURVIVAL, GENERATIONS}
            ) or start != island(Experiment.model_validate(config)).model_dump(
                mode="json"
            ):
                raise ValueError("Unexpected founder or treatment settings.")
    if protocol[0] != protocol[1] or (
        not (
            social_pair
            or extended_pair
            or agency_pair
            or ecology_pair
            or mixed_pair
            or learning_pair
            or scarcity_pair
            or resource_pair
            or aid_pair
            or civic_pair
            or legacy_pair
        )
        and initial[0] != initial[1]
    ):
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
        "social_pair": social_pair,
        "extended_pair": extended_pair,
        "agency_pair": agency_pair,
        "ecology_pair": ecology_pair,
        "mixed_pair": mixed_pair,
        "learning_pair": learning_pair,
        "scarcity_pair": scarcity_pair,
        "resource_pair": resource_pair,
        "aid_pair": aid_pair,
        "civic_pair": civic_pair,
        "legacy_pair": legacy_pair,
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
