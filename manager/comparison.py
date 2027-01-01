"""Stream decisions into reproducible, observer-only model comparisons."""

from collections import Counter, defaultdict
from collections.abc import Iterable
from statistics import correlation, mean, median

from genesis.report import _built, _gini
from genesis.social import MUTUAL_THRESHOLD

from .registry import REGISTRY

# Count metrics are reported per selected actor, including inactive actors.
COUNTS = (
    "contests",
    "messages",
    "reply_turns",
    "designs",
    "assistance",
    "departures",
    "decisions",
    "accepted",
    "rejected",
    "failures",
    "repeat_rejections",
    "trades",
    "paid_jobs",
    "cooperation",
    "rivalry_starts",
    "rivalry_ends",
    "proposals",
    "ratifications",
    "enterprises",
    "votes",
    "motions_passed",
    "decisive_votes",
    "elections_won",
    "plans",
    "reflections",
    "model_calls",
)


def ratio(numerator, denominator):
    return round(numerator / denominator, 4) if denominator else None


def profile(agents: dict, actor: str, state: dict, initial: dict) -> dict:
    agent = agents[actor]
    bonds = agent.get("bonds", {})
    incoming = [
        peer["bonds"][actor]["trust"]
        for peer in agents.values()
        if actor in peer.get("bonds", {})
    ]
    friends = 0
    for key, bond in bonds.items():
        other = agents[key].get("bonds", {}).get(actor)
        if (
            other
            and min(bond["trust"], bond["affinity"], other["trust"], other["affinity"])
            >= MUTUAL_THRESHOLD
        ):
            friends += 1
    orgs = [
        o
        for o in state.get("organizations", {}).values()
        if o.get("ratified_at") is not None
    ]
    units = sum(agent["inventory"].values())
    return {
        "children": sum(
            actor in birth["parents"]
            for birth in state.get("atlas", {}).get("births", {}).values()
        ),
        "conflict_deaths": int(
            state.get("atlas", {})
            .get("survival", {})
            .get("causes", {})
            .get(actor, {})
            .get("cause")
            == "conflict"
        ),
        "deaths": int(actor in state.get("atlas", {}).get("deaths", {})),
        "inventory": units,
        "inventory_change": units
        - sum(initial["agents"].get(actor, {}).get("inventory", {}).values()),
        "properties": sum(
            actor in h["members"] and h.get("built_at") is not None
            for h in state.get("commons", {}).values()
        ),
        "memberships": sum(actor in o["members"] for o in orgs),
        "offices": sum(actor == o.get("leader") for o in orgs),
        "friends": friends,
        **{
            kind: sum(kind in terms for terms in agent.get("pacts", {}).values())
            for kind in (
                "romance",
                "marriage",
                "family",
                "alliance",
                "truce",
                "belief",
                "tradition",
                "currency",
            )
        },
        "degree_fraction": ratio(len(bonds), len(agents) - 1),
        "trust_given": mean(b["trust"] for b in bonds.values()) if bonds else None,
        "trust_received": mean(incoming) if incoming else None,
    }


def compare(
    spec: dict,
    initial: dict,
    state: dict,
    events: Iterable[dict],
    elapsed: float,
    *,
    actor: str = "",
    model: str = "",
    developer: str = "",
    lineage: str = "",
    trait: str = "",
    action: str = "",
) -> dict:
    agents = state["agents"]
    members = defaultdict(list)
    rows = {}
    facets = defaultdict(set)
    for key, a in sorted(agents.items()):
        name = spec.get("assignments", {}).get(key, spec.get("model", "unknown"))
        if spec.get("geography") and key not in spec["assignments"]:
            name = spec["assignments"][
                f"a{(int(key[1:]) - 1) % spec['population'] + 1:03}"
            ]
        metadata = REGISTRY.get(name, {})
        values = {
            "actor": key,
            "model": name,
            "developer": metadata.get("developer") or "Unknown",
            "lineage": metadata.get("lineage") or "Unknown",
        }
        for field, value in values.items():
            facets[field].add(value)
        facets["trait"].update(a.get("traits", {}))
        filters = {
            "actor": actor,
            "model": model,
            "developer": developer,
            "lineage": lineage,
        }
        if any(value and values[k] != value for k, value in filters.items()) or (
            trait and a.get("traits", {}).get(trait, 0) < 0.5
        ):
            continue
        members[name].append(key)
        rows[key] = {
            **values,
            "name": a["name"],
            "traits": a.get("traits", {}),
            **profile(agents, key, state, initial),
        }
    counts = defaultdict(Counter)
    previous = {}
    motions = {}
    peaks = defaultdict(dict)
    for e in events:
        if e.get("source") == "conversation":
            facets["action"].add("say")
            if (not action or action == "say") and e["outcome"] == "accepted":
                counts[e["actor"]]["messages"] += 1
            continue
        if e.get("source", "model") not in ("model", "routine"):
            continue
        p = e.get("proposal") or {}
        kind = p.get("action") or "(invalid)"
        facets["action"].add(kind)
        if kind == "motion" and e["outcome"] == "accepted":
            motions[p.get("organization"), e["tick"]] = e["actor"]
        if action and kind != action:
            continue
        key = e["actor"]
        c = counts[key]
        c["decisions"] += 1
        c["reply_turns"] += e.get("trigger") == "reply"
        if e.get("source", "model") == "model":
            c["model_calls"] += 1
            usage = e.get("usage") or {}
            c["failures"] += usage.get("prior_failures", 0) + max(
                0, usage.get("attempts", 1) - 1
            )
            for field in ("latency_ms", "output_tokens", "cold"):
                if usage.get(field) is not None:
                    c[field] += usage[field]
                    c[field + "_n"] += 1
            for field in ("memory", "swap_used"):
                if usage.get(field) is not None:
                    peaks[key][field] = max(peaks[key].get(field, 0), usage[field])
        if e["outcome"] == "provider_error":
            c["failures"] += 1
            previous.pop(key, None)
            continue
        if e["outcome"] != "accepted":
            c["rejected"] += 1
            mistake = (kind, e["outcome"])
            c["repeat_rejections"] += previous.get(key) == mistake
            previous[key] = mistake
            continue
        previous.pop(key, None)
        c["accepted"] += 1
        c["plans"] += bool(p.get("plan"))
        c["reflections"] += bool(p.get("reflection"))
        order = (
            (e.get("order_before") or {}).get("action") if kind == "fulfill" else None
        )
        c["messages"] += kind == "say"
        c["contests"] += kind == "contest" or (
            kind == "press_claim" and bool(e.get("conflict"))
        )
        c["designs"] += kind == "design"
        c["departures"] += kind == "travel"
        c["assistance"] += kind == "assist"
        c["trades"] += kind in ("accept", "buy", "treaty_trade") or order == "vend"
        c["paid_jobs"] += kind == "work" or order == "hire"
        c["cooperation"] += kind in ("give", "accept", "deposit", "contribute")
        c["proposals"] += kind in ("propose", "found", "motion")
        c["votes"] += kind in ("support", "oppose", "vote_yes", "vote_no")
        change = e.get("relationship") or {}
        c["rivalry_starts"] += change.get("after") == "rivalry"
        c["rivalry_ends"] += change.get("before") == "rivalry"
        before, after = (
            (e.get("organization_before") or {}),
            (e.get("organization_after") or {}),
        )
        if before.get("ratified_at") is None and after.get("ratified_at") is not None:
            founder = p.get("organization")
            counts[founder]["ratifications"] += 1
            counts[founder]["enterprises"] += after.get("kind") == "enterprise"
        if _built(e):
            counts[e["institution_after"]["founder"]]["ratifications"] += 1
        motion = before.get("motion")
        if kind == "support" and motion and not after.get("motion"):
            c["decisive_votes"] += 1
            proposer = motions.get((p.get("organization"), motion["proposed_at"]))
            if proposer:
                counts[proposer]["motions_passed"] += 1
            if motion["rule"] == "elect":
                counts[motion["target"]]["elections_won"] += 1
    groups = []
    for name, ids in sorted(members.items()):
        n = len(ids)
        units = [rows[key]["inventory"] for key in ids]
        totals = sum((counts[key] for key in ids), Counter())
        snapshot = {}
        for field in profile(agents, ids[0], state, initial):
            samples = [rows[key][field] for key in ids if rows[key][field] is not None]
            snapshot[field] = round(mean(samples), 4) if samples else None
        for key in ids:
            rows[key].update({field: counts[key][field] for field in COUNTS})
        data = {
            **snapshot,
            "median_inventory": median(units),
            "inventory_gini": round(_gini(units), 4),
            **{field: ratio(totals[field], n) for field in COUNTS},
            "acceptance_fraction": ratio(totals["accepted"], totals["decisions"]),
            "cooperation_fraction": ratio(totals["cooperation"], totals["decisions"]),
            "latency_ms": ratio(totals["latency_ms"], totals["latency_ms_n"]),
            "output_tokens_per_call": ratio(
                totals["output_tokens"], totals["output_tokens_n"]
            ),
            "output_tokens": ratio(totals["output_tokens"], n)
            if totals["output_tokens_n"] == totals["model_calls"]
            else None,
            "cold_fraction": ratio(totals["cold"], totals["cold_n"]),
            "decisions_per_wall_second": ratio(totals["decisions"], elapsed * n),
        }
        for field in ("memory", "swap_used"):
            peak = max(
                (peaks[k][field] for k in ids if field in peaks[k]), default=None
            )
            data["peak_" + field + "_mib"] = (
                ratio(peak, 2**20) if peak is not None else None
            )
        groups.append({"model": name, "n": n, "metrics": data})
    x = [r["inventory"] for r in rows.values()]
    y = [r["friends"] for r in rows.values()]
    return {
        "start": initial["tick"],
        "end": state["tick"],
        "elapsed_seconds": round(elapsed, 3),
        "inventory_friends_pearson": round(correlation(x, y), 4)
        if len(x) >= 3 and len(set(x)) > 1 and len(set(y)) > 1
        else None,
        "facets": {k: sorted(v) for k, v in facets.items()},
        "groups": groups,
        "people": list(rows.values()),
    }
