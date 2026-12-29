"""Checkpoint projections grouped by founding population, independent of model tag."""

from collections import Counter, defaultdict
from statistics import mean

from .comparison import compare, ratio


def project(initial, state, events, elapsed, query="", page=0):
    atlas = state["atlas"]
    origin = atlas["origins"]
    totals = defaultdict(Counter)
    first = defaultdict(dict)
    history = defaultdict(list)
    matches = Counter()
    milestones = defaultdict(set)
    routes = set()
    exchanges = set()
    migrations = set()
    conflicts = set()

    def record():
        for event in events:
            yield event
            actor = event["actor"]
            if actor not in origin:
                continue
            civ = origin[actor]
            c = totals[civ]
            c["token charge"] += event.get("budget_tokens", 0)
            if event["outcome"] != "accepted":
                continue
            p = event.get("proposal") or {}
            action = p.get("action")
            hour = event["tick"]
            stage = event.get("stage")
            dest = p.get("target", "")
            label = " ".join(
                filter(
                    None,
                    [
                        action,
                        stage,
                        event.get("project"),
                        p.get("kind"),
                        p.get("rule"),
                        event.get("artifact"),
                        p.get("title"),
                        (event.get("invitation") or {}).get("pact"),
                        (event.get("invitation") or {}).get("terms"),
                        dest,
                    ],
                )
            )
            if action == "arrival" and dest != event["location"]:
                routes.add((dest, event["location"]))
            if event.get("first_contact"):
                label += " · first contact " + ", ".join(event["first_contact"])
            if (
                action in ("accept", "buy", "buy_method", "fulfill", "work")
                and dest in origin
                and origin[dest] != civ
            ):
                c["cross-origin exchanges"] += 1
                exchanges.add(
                    tuple(sorted([atlas["homes"][civ], atlas["homes"][origin[dest]]]))
                )
            if event.get("contact_response"):
                label += " · contact response"
            if event.get("birth"):
                label += " · birth " + event["birth"]
            if action == "settle":
                coast = "beach_" + event["location"].split("_")[-1]
                if coast != atlas["homes"][civ]:
                    migrations.add((atlas["homes"][civ], coast))
                    label += " · migration"
            if action == "contest":
                conflicts.add(event["location"])
            if stage in ("validated", "failed", "adopted", "unsupported"):
                owner = (
                    atlas["projects"].get(event.get("project"), {}).get("owner", actor)
                )
                totals[origin[owner]][stage] += 1
                if stage == "validated" and any(
                    i != owner for i in event.get("contributors", [])
                ):
                    totals[origin[owner]]["collaborative validations"] += 1
                first[origin[owner]].setdefault("first " + stage + " hour", hour)
            if event.get("artifact") == "water transport":
                first[civ].setdefault("first maritime hour", hour)
            c[action] += 1
            c["food produced"] += event.get("food_produced", 0)
            if action == "gather" and p.get("resource") == "food":
                c["food gathered"] += 1
            if event.get("revision_of"):
                label += " · revision of " + event["revision_of"]
            if event.get("learned_from"):
                if origin[event["learned_from"]] != civ:
                    c["cross-origin adoptions"] += 1
                label += " · taught by " + event["learned_from"]
            if (event.get("organization_after") or {}).get("ratified_at") == hour and (
                event.get("organization_before") or {}
            ).get("ratified_at") is None:
                org = event["organization_after"]
                label += " · ratified " + org["kind"] + " " + org["title"]
            if action == "death" and not any(
                v == civ
                and atlas["deaths"].get(k, hour + 1) > hour
                and atlas["births"].get(k, {}).get("hour", 0) <= hour
                for k, v in origin.items()
            ):
                label += " · population collapse"
            if (
                action in ("rest", "consume", "move", "gather", "say")
                and not event.get("first_contact")
                and not event.get("contact_response")
            ):
                continue
            for group in {
                civ,
                *[
                    i
                    for pair in event.get("first_contact", [])
                    for i in pair.split("-")
                ],
            }:
                kind = (
                    action,
                    stage,
                    (event.get("invitation") or {}).get("pact"),
                    p.get("kind"),
                    event.get("artifact"),
                )
                title = ("First · " if kind not in milestones[group] else "") + label
                milestones[group].add(kind)
                if (
                    query.casefold()
                    in f"{hour} {actor} {title} {event['location']}".casefold()
                ):
                    if matches[group] // 100 == page:
                        history[group].append([hour, actor, title, event["location"]])
                    matches[group] += 1

    data = compare({"assignments": origin}, initial, state, record(), elapsed)
    rows = {}
    for group in data["groups"]:
        civ = group["model"]
        living = [k for k in origin if origin[k] == civ and k not in atlas["deaths"]]
        n = len(living)
        c = totals[civ]
        m = group["metrics"]
        relationships = Counter()
        names = defaultdict(set)
        for member in living:
            for peer, terms in state["agents"][member]["pacts"].items():
                if peer in atlas["deaths"]:
                    continue
                if "community_name" in terms:
                    names[terms["community_name"]].add(member)
                if origin[peer] != civ:
                    relationships.update(terms.keys())
        rows[civ] = {
            "community name": next(
                (
                    title
                    for title, voters in sorted(names.items())
                    if len(voters) > n / 2
                ),
                None,
            ),
            "union links": relationships["union"],
            "trade agreements": relationships["trade_agreement"],
            "boundary agreements": relationships["boundary"],
            "cross-origin alliances": relationships["alliance"],
            "cross-origin truces": relationships["truce"],
            "living": n,
            "net growth": n - atlas["size"] // len(atlas["homes"]),
            "births": sum(origin[k] == civ for k in atlas["births"]),
            "deaths": sum(origin[k] == civ for k in atlas["deaths"]),
            "mean age": round(mean(state["agents"][k]["age"] for k in living), 2)
            if n
            else None,
            "living inventory": sum(
                sum(state["agents"][k]["inventory"].values()) for k in living
            ),
            "sites observed": len({s for k in living for s in atlas["visited"][k]}),
            "foreign settlements": sum(
                origin[k] == civ
                and loc.split("_")[-1] != atlas["homes"][civ].split("_")[-1]
                for k, loc in atlas["settlements"].items()
            ),
            "designs per decision": ratio(c["design"], m["decisions"] * group["n"]),
            "validated per living person": ratio(c["validated"], n),
            "first contacts": sum(civ in pair.split("-") for pair in atlas["contacts"]),
            "first validated hour": first[civ].get("first validated hour"),
            "first maritime hour": first[civ].get("first maritime hour"),
            "rejection fraction": ratio(m["rejected"], m["decisions"]),
            **{
                name: c[name]
                for name in (
                    "food gathered",
                    "food produced",
                    "settle",
                    "design",
                    "revise",
                    "collaborative validations",
                    "cross-origin adoptions",
                    "test",
                    "assist",
                    "validated",
                    "failed",
                    "unsupported",
                    "adopted",
                    "teach",
                    "buy_method",
                    "travel",
                    "cross-origin exchanges",
                    "dispute",
                    "contest",
                    "yield_claim",
                    "token charge",
                )
            },
            **m,
        }
    return {
        "rows": rows,
        "timeline": history,
        "matches": matches,
        "routes": sorted(routes),
        "exchanges": sorted(exchanges),
        "migrations": sorted(migrations),
        "conflicts": sorted(conflicts),
    }
