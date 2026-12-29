"""Experiment 006. The atlas is private engine state, never a model observation."""

from math import ceil
from random import Random

from .world import Geography, Site

TERRAIN = ("beach", "forest", "river", "fields", "lake", "mountain")
ARGS = {
    "idea": {"title", "message"},
    "design": {"title", "target", "message"},
    "revise": {"title", "target", "message"},
    "test": {"target"},
    "assist": {"target"},
    "produce": {"target"},
    "abandon": {"target"},
    "teach": {"target", "title"},
    "offer_method": {"target", "title", "requested"},
    "buy_method": {"target", "title", "resource"},
    "travel": {"target"},
    "settle": set(),
    "cultivate": set(),
    "dispute": {"target"},
    "contest": {"target"},
    "yield_claim": {"target"},
    "parent": {"target"},
    "share_map": {"target"},
}
ALIASES = {
    "boat": "water transport",
    "sailing": "water transport",
    "raft": "water transport",
    "water transportation": "water transport",
    "farming": "agriculture",
    "food preservation": "preservation",
    "tool": "toolmaking",
}


def generate(request, arm):
    g = request.geography or Geography()
    n = len(arm) // request.inhabitants
    origins = {a: chr(65 + i // request.inhabitants) for i, a in enumerate(arm)}
    slots = sorted(set(origins.values()))
    Random(f"slots:{request.assignment_seed}").shuffle(slots)
    tags = Random(request.seed).sample(range(1000, 9999), n)
    sites = {}
    starts = {}
    scale = g.area * g.resources // 10
    for tag, civ in zip(tags, slots, strict=True):
        names = [f"{t}_{tag}" for t in TERRAIN]
        starts[civ] = names[0]
        for i, (name, stock) in enumerate(
            zip(
                names,
                [
                    {"food": 2, "wood": 1},
                    {"wood": 6, "food": 1},
                    {"water": 6},
                    {"food": 6},
                    {"water": 4, "food": 1},
                    {"wood": 1},
                ],
                strict=True,
            )
        ):
            sites[name] = {
                "routes": [names[j] for j in [(i + 1) % 6, (i - 1) % 6, (i + 3) % 6]],
                "stock": {
                    k: v * scale // (2 if k == "water" and g.climate == "dry" else 1)
                    for k, v in stock.items()
                },
            }
    return {
        "study": "archipelago-v2/006",
        "hypothesis": "Observe independent development in a shared environment.",
        "sites": sites,
        "origins": origins,
        "placements": {a: starts[c] for a, c in origins.items()},
        "geography": g,
        "max_decisions": request.duration_hours * g.limit,
    }


def initialize(w, c):
    origins = c.origins
    homes = {v: c.placements[k] for k, v in origins.items()}
    tags = sorted(homes.values())
    Random(f"coast:{c.seed}").shuffle(tags)
    size = c.population // len(homes)
    for i, key in enumerate(sorted(w.agents)):
        person = w.agents[f"a{i % size + 1:03}"].model_copy(deep=True)
        person.location = c.placements[key]
        person.goal = "Meet my needs"
        person.ambition = ""
        person.background = f"Experienced in {person.skill}"
        w.agents[key] = person
    w.atlas = {
        "seed": c.seed,
        "rules": c.geography.model_dump(),
        "homes": homes,
        "coasts": tags,
        "origins": dict(origins),
        "size": c.population,
        "visited": {k: [v.location] for k, v in w.agents.items()},
        "reports": {},
        "projects": {},
        "methods": {},
        "taught": {},
        "artifacts": {},
        "passages": {},
        "contacts": {},
        "claims": {},
        "disputes": [],
        "settlements": {},
        "births": {},
        "deaths": {},
        "minerals": {
            k: c.geography.area * c.geography.resources // 10
            for k in w.sites
            if k.startswith("mountain")
        },
    }

    if c.study == "archipelago-v2/006":
        w.atlas["protocol"] = 2
        w.atlas["method_offers"] = {}
        w.atlas["next_round_size"] = c.population


def reserve_round(w, config):
    """Reserve the next scheduled hour before birthdays or arrivals can expand it."""
    a = w.atlas
    if a.get("protocol") != 2:
        return
    tick = w.tick + 1
    if w.tick % config.decision_interval:
        a["next_round_size"] = 0
        return
    year = 24 * a["rules"]["aging_days"]
    count = 0
    for k, person in w.agents.items():
        if k in a["deaths"] or a["passages"].get(k, {}).get("arrival", 0) > tick:
            continue
        birthday = (tick - a["births"].get(k, {}).get("hour", 0)) % year == 0
        if 18 <= person.age + int(birthday) < a["rules"]["lifespan"]:
            count += 1
    a["next_round_size"] = count


def requirement(rules, fn):
    spec = rules["capabilities"].get(fn)
    return (
        spec
        if isinstance(spec, dict)
        else {"effort": spec, "materials": {"wood": 1}, "skill": None}
    )


def method_offers(w, k, peers):
    loc = w.agents[k].location
    return {
        seller: offer
        for seller, offer in sorted(w.atlas["method_offers"].get(k, {}).items())
        if seller in peers and offer["site"] == loc and 0 < w.tick - offer["hour"] < 48
    }


def observe(w, k, peers):
    a = w.atlas
    loc = w.agents[k].location
    projects = {
        i: p
        for i, p in a["projects"].items()
        if p["owner"] == k
        or (p["owner"] in peers and p["location"] == loc and p["stage"] == "proposed")
    }
    modern = a.get("protocol") == 2
    if modern:
        # Rotate older projects into view, keeping local actionable ones first.
        ordered = sorted(
            projects,
            key=lambda i: (
                projects[i]["location"] != loc,
                projects[i]["stage"] not in {"validated", "produced", "proposed"},
                -projects[i]["hour"],
                i,
            ),
        )
        if len(ordered) > 6:
            ordered = ordered[:5] + [
                ordered[5 + w.agents[k].turns % (len(ordered) - 5)]
            ]
        projects = {i: projects[i] for i in ordered}
    return {
        "climate": a["rules"]["climate"],
        "terrain": loc.split("_")[0],
        "mineral_deposit": a["minerals"].get(loc, 0),
        "visited": a["visited"][k],
        "reported": a["reports"].get(k, []),
        "projects": dict(
            sorted(projects.items(), key=lambda x: (x[1]["hour"], x[0]))[-6:]
        ),
        "methods": a["methods"].get(k, []),
        "artifacts": a["artifacts"].get(k, []),
        "disputes": [p for p in peers if sorted([p, k]) in a["disputes"]],
        "research": "Idea: title and message. Design: title, target (short function), message (hypothesis and test). Revise: target an existing project, supply new title and test. Tests and production each spend listed materials. Testing may require a skilled collaborator. Teach a method by title or offer it for one item. Offers expire in 48 hours. Claims in conversation are unverified."
        if modern
        else "Idea: title and message. Design: title, target (short physical function), message (hypothesis and test). Test or assist a project by ID with one wood per effort. Produce a validated design by ID with wood. Teach a method by title to a peer. Claims in conversation are unverified.",
        **(
            {"revision": True, "method_offers": method_offers(w, k, peers)}
            if modern
            else {}
        ),
        "growth": a["rules"]["growth"],
        "terms": "Pact titles describe voluntary terms for the participants only. A family pact permits either adult to initiate parenthood when growth is enabled. Use abstract simulated effects only. Never describe weapons or attack plans.",
    }


def choices(context):
    local = context["local"]
    peers = context["peers"]
    yield "idea", {"title": None, "message": None}
    yield "design", {"title": None, "target": None, "message": None}
    for i, p in local["projects"].items():
        own = p["owner"] == context["id"]
        if local.get("revision"):
            if own and p["stage"] not in ("idea", "unsupported"):
                yield "revise", {"target": [i], "title": None, "message": None}
            if p["location"] != context["self"]["location"]:
                continue
        if p["stage"] == "proposed":
            yield "test" if own else "assist", {"target": [i]}
            if own:
                yield "abandon", {"target": [i]}
        if own and p["stage"] in ("validated", "produced", "reproducible"):
            yield "produce", {"target": [i]}
    for method in local["methods"]:
        yield "produce", {"target": [method]}
        yield "teach", {"target": list(peers), "title": [method]}
        if local.get("revision"):
            yield (
                "offer_method",
                {
                    "target": list(peers),
                    "title": [method],
                    "requested": ["food", "water", "wood"],
                },
            )
    for seller, offer in local.get("method_offers", {}).items():
        yield (
            "buy_method",
            {
                "target": [seller],
                "title": [offer["method"]],
                "resource": [offer["price"]],
            },
        )
    if "water transport" in local["artifacts"] and local["terrain"] == "beach":
        yield "travel", {"target": ["east", "west"]}
    if "agriculture" in local["artifacts"] and local["terrain"] == "fields":
        yield "cultivate", {}
    yield "settle", {}
    yield "share_map", {"target": list(peers)}
    yield "dispute", {"target": list(peers)}
    for action in ("contest", "yield_claim"):
        yield action, {"target": local["disputes"]}
    if local["growth"]:
        yield (
            "parent",
            {
                "target": [
                    i
                    for i in peers
                    if "family" in context["pacts"]["active"].get(i, {})
                ]
            },
        )


def sight(w, k, event):
    a = w.atlas
    loc = w.agents[k].location
    if loc not in a["visited"][k]:
        a["visited"][k].append(loc)
        event["discovered"] = loc
    for peer, person in sorted(w.agents.items()):
        if person.location != loc or a["origins"][k] == a["origins"][peer]:
            continue
        pair = "-".join(sorted([a["origins"][k], a["origins"][peer]]))
        if pair not in a["contacts"]:
            a["contacts"][pair] = {
                "hour": w.tick,
                "initiator": k,
                "witness": peer,
                "location": loc,
            }
            event.setdefault("first_contact", []).append(pair)


def act(w, k, p, e):
    a = w.atlas
    g = a["rules"]
    person = w.agents[k]
    loc = person.location
    stock = person.inventory
    verb, t = p.action, p.target
    projects = a["projects"]
    methods = a["methods"].setdefault(k, [])
    items = a["artifacts"].setdefault(k, [])
    rng = Random(f"{a['seed']}:{w.tick}:{k}:{verb}")
    modern = a.get("protocol") == 2
    if verb in ("idea", "design", "revise"):
        fn = (t or "").lower()
        if verb == "revise":
            prev = projects.get(t)
            if (
                not modern
                or not prev
                or prev["owner"] != k
                or prev["stage"] in ("unsupported", "idea")
                or prev["hour"] >= w.tick
            ):
                return "unknown_project"
            fn = prev["function"]
        elif not modern or fn not in g["capabilities"]:
            fn = ALIASES.get(fn, fn)
        stage = (
            "idea"
            if verb == "idea"
            else "proposed"
            if fn in g["capabilities"]
            else "unsupported"
        )
        key = f"{k}-{w.tick}"
        projects[key] = {
            "owner": k,
            "hour": w.tick,
            "title": p.title,
            "function": fn,
            "plan": p.message,
            "location": loc,
            "stage": stage,
            "effort": 0,
            "contributors": [],
            "required": requirement(g, fn)["effort"],
        }
        if modern:
            spec = requirement(g, fn)
            if stage == "proposed":
                projects[key].update(
                    materials=spec["materials"], skill=spec.get("skill")
                )
            if verb == "revise":
                projects[key]["revision_of"] = t
                e["revision_of"] = t
            # Conditions are observations, not causal attributions.
            e["conditions"] = {
                "climate": g["climate"],
                "needs": dict(person.needs),
                "inventory": dict(stock),
            }
        e.update(project=key, stage=stage)
    elif verb in ("test", "assist", "produce", "abandon"):
        project = projects.get(t)
        learned = verb == "produce" and t in methods
        if not learned and (
            not project
            or project["location"] != loc
            or (project["owner"] == k) == (verb == "assist")
        ):
            return "unknown_project"
        if not learned:
            if project["hour"] >= w.tick:
                return "too_early"
            if verb == "assist" and w.agents[project["owner"]].location != loc:
                return "absent"
            if project["stage"] not in (
                ("validated", "produced", "reproducible")
                if verb == "produce"
                else ("proposed",)
            ):
                return "wrong_stage"
        if verb == "abandon":
            project["stage"] = "abandoned"
        else:
            spec = requirement(g, t if learned else project["function"])
            if (
                verb != "produce"
                and spec.get("skill")
                and person.skill != spec["skill"]
            ):
                return "needs_skill"
            for item, units in sorted(spec["materials"].items()):
                remaining = (
                    a["minerals"].get(loc, 0)
                    if item == "mineral"
                    else stock.get(item, 0)
                )
                if remaining < units:
                    return "needs_" + item
            for item, units in spec["materials"].items():
                if item == "mineral":
                    a["minerals"][loc] -= units
                else:
                    stock[item] -= units
            if modern:
                e["spent"] = spec["materials"]
            if verb == "produce":
                fn = t if learned else project["function"]
                if fn not in items:
                    items.append(fn)
                    if learned and fn in a["taught"].get(k, {}):
                        e["learned_from"] = a["taught"][k][fn]
                if not learned:
                    project["stage"] = (
                        "produced"
                        if project["stage"] == "validated"
                        else "reproducible"
                    )
                    if "manufacturing" in items and fn != "manufacturing":
                        project["stage"] = "reproducible"
                    if project["stage"] == "reproducible" and fn not in methods:
                        methods.append(fn)
                e["artifact"] = fn
            else:
                project["effort"] += 1 + int("energy" in items)
                if k not in project["contributors"]:
                    project["contributors"].append(k)
                if project["effort"] >= project["required"]:
                    project["stage"] = (
                        "validated"
                        if rng.random() < (0.9 if "toolmaking" in items else 0.75)
                        else "failed"
                    )
                    project["hour"] = w.tick
                    if modern:
                        e["contributors"] = list(project["contributors"])
        e.update(
            project=t,
            stage=("adopted" if "learned_from" in e else "replicated")
            if learned
            else project["stage"],
        )
    elif verb == "travel":
        if (
            not loc.startswith("beach_")
            or "water transport" not in items
            or t not in ("east", "west")
        ):
            return "unreachable"
        distance = g["distance"] * (2 if g["climate"] == "rough" else 1)
        cost = ceil(distance / (24 if "preservation" in items else 12))
        if cost > (20 if "storage" in items else 10):
            return "capacity_exceeded"
        if min(stock["food"], stock["water"]) < cost:
            return "insufficient_supplies"
        stock["food"] -= cost
        stock["water"] -= cost
        coasts = a["coasts"]
        dest = coasts[(coasts.index(loc) + (1 if t == "east" else -1)) % len(coasts)]
        if rng.random() > (0.98 if "navigation" in items else 0.8):
            dest = loc
        a["passages"][k] = {
            "arrival": w.tick + distance,
            "destination": dest,
            "origin": loc,
        }
        person.location = "sea_" + k
        w.sites[person.location] = Site(routes=[], stock={})
    elif verb == "cultivate":
        if (
            not loc.startswith("fields_")
            or "agriculture" not in items
            or not stock["water"]
        ):
            return "unavailable"
        stock["water"] -= 1
        stock["food"] += 2
        e["food_produced"] = 2
    elif verb == "settle":
        cost = 0 if "construction" in items else 1
        if stock["wood"] < cost:
            return "needs_wood"
        stock["wood"] -= cost
        a["settlements"][k] = loc
    else:
        other = w.agents.get(t)
        if not other or t == k or other.location != loc:
            return "invalid_recipient"
        pair = sorted([k, t])
        if verb == "offer_method" and modern:
            if p.title not in methods:
                return "unknown_method"
            offers = a["method_offers"].setdefault(t, {})
            if k in offers and w.tick - offers[k]["hour"] < 48:
                return "offer_pending"
            offers[k] = {
                "hour": w.tick,
                "site": loc,
                "price": p.requested,
                "method": p.title,
            }
        elif verb == "buy_method" and modern:
            offer = method_offers(w, k, [t]).get(t)
            if (
                not offer
                or offer["method"] != p.title
                or offer["price"] != p.resource
                or p.title not in a["methods"].get(t, [])
            ):
                return "no_matching_offer"
            if p.title in methods:
                return "already_known"
            if not stock.get(p.resource, 0):
                return "insufficient_payment"
            stock[p.resource] -= 1
            other.inventory[p.resource] += 1
            methods.append(p.title)
            a["taught"].setdefault(k, {})[p.title] = t
            del a["method_offers"][k][t]
            e["method_purchase"] = offer
        elif verb in ("buy_method", "offer_method"):
            return "disabled"
        elif verb == "teach":
            if p.title not in methods:
                return "unknown_method"
            known = a["methods"].setdefault(t, [])
            if p.title in known:
                return "already_known"
            known.append(p.title)
            a["taught"].setdefault(t, {})[p.title] = k
        elif verb == "share_map":
            records = (
                a["visited"][k] if "communication" in items else a["visited"][k][-4:]
            )
            a["reports"][t] = sorted(set(a["reports"].get(t, []) + records))
        elif verb == "parent":
            if (
                not g["growth"]
                or "family" not in person.pacts.get(t, {})
                or min(person.age, other.age) < 18
            ):
                return "no_family"
            if len(w.agents) - len(a["deaths"]) >= g["limit"]:
                return "population_limit"
            if any(
                w.tick - b["hour"] < 24 * g["aging_days"]
                and set(pair) & set(b["parents"])
                for b in a["births"].values()
            ):
                return "too_soon"
            source = {"initiator": k, "partner": t, "random": rng.choice(pair)}[
                g["descent"]
            ]
            origin = a["origins"][source]
            slot = next(
                (
                    f"a{i:03}"
                    for i in range(a["size"] + 1, 1000)
                    if f"a{i:03}" not in w.agents
                    and a["origins"][f"a{(i - 1) % a['size'] + 1:03}"] == origin
                ),
                None,
            )
            if not slot:
                return "identity_limit"
            parent = w.agents[source]
            child = type(person)(
                name=slot,
                age=0,
                location=loc,
                inventory={"food": 0, "wood": 0, "water": 0},
                needs={"food": 0, "water": 0},
                skill=parent.skill,
                traits=parent.traits.copy(),
                goal="Meet my needs",
                values=parent.values[:1],
                background="Raised locally",
            )
            w.agents[slot] = child
            a["origins"][slot] = origin
            a["visited"][slot] = [loc]
            a["births"][slot] = {"hour": w.tick, "parents": pair}
            e["birth"] = slot
        elif verb == "dispute":
            if pair in a["disputes"]:
                return "already_disputed"
            a["disputes"].append(pair)
        elif pair not in a["disputes"]:
            return "no_dispute"
        else:
            winner = t
            if verb == "contest":
                if not stock["food"]:
                    return "needs_food"
                stock["food"] -= 1
                if rng.random() < (
                    0.25 if "defense" in a["artifacts"].get(t, []) else 0.5
                ):
                    winner = k
            a["claims"][loc] = winner
            a["disputes"].remove(pair)
            e["control"] = winner
    return "accepted"


def clock(w):
    a = w.atlas
    for k, person in sorted(w.agents.items()):
        if k in a["deaths"]:
            continue
        trip = a["passages"].get(k)
        event = {
            "tick": w.tick,
            "source": "environment",
            "origin": a["origins"][k],
            "trigger": "scheduled",
            "actor": k,
            "outcome": "accepted",
        }
        if trip and trip["arrival"] == w.tick:
            del w.sites[person.location]
            person.location = trip["destination"]
            del a["passages"][k]
            arrival = dict(
                event,
                location=person.location,
                proposal={
                    "action": "arrival",
                    "target": trip["origin"],
                    "summary": "Passage ended",
                },
            )
            sight(w, k, arrival)
            yield arrival
        if (w.tick - a["births"].get(k, {}).get("hour", 0)) % (
            24 * a["rules"]["aging_days"]
        ) == 0:
            person.age += 1
            if person.age >= a["rules"]["lifespan"]:
                a["deaths"][k] = w.tick
                if a.get("protocol") == 2:
                    for peer in list(person.pacts):
                        w.agents[peer].pacts.pop(k, None)
                    person.pacts.clear()
                    a["disputes"] = [pair for pair in a["disputes"] if k not in pair]
                    a["claims"] = {
                        loc: owner for loc, owner in a["claims"].items() if owner != k
                    }
                    a["settlements"].pop(k, None)
                old = person.location
                person.location = "deceased"
                if a["passages"].pop(k, None):
                    del w.sites[old]
                yield dict(
                    event,
                    location=old,
                    proposal={"action": "death", "summary": "End of lifespan"},
                )
