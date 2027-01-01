"""Experiment 006. The atlas is private engine state, never a model observation."""

import re
from copy import deepcopy
from math import ceil
from random import Random

from . import (
    agency,
    aid,
    civic,
    coastal,
    community,
    dialogue,
    ecology,
    generations,
    kinship,
    learning,
    scarcity,
    survival,
    writing,
)
from .world import Geography, Site

TERRAIN = ("beach", "forest", "river", "fields", "lake", "mountain")
ARGS = {
    **writing.ARGS,
    **ecology.ARGS,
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
        "study": generations.STUDIES.get(
            request.template,
            survival.DESIGN
            if request.template == "006C"
            else community.DESIGN
            if request.template == "006B"
            else "archipelago-v2/006",
        ),
        "hypothesis": "How do local losses, attraction and hopes for future generations affect voluntary partnerships, parenthood and knowledge sharing?"
        if request.template == "006N"
        else "What institutions, customs, diplomacy, exchange or conflicts emerge when communities can govern themselves?"
        if request.template == "006M"
        else "How do mixed models, visible distress, social memory and voluntary aid affect community survival?"
        if request.template == "006L"
        else "How do personal relationships, family preferences, action feedback, resource choices and coastal opportunities affect cooperation, generations and discovery?"
        if request.template == "006K"
        else "Can self-directed invention and shared infrastructure sustain communities under resource pressure?"
        if request.template == "006J"
        else "How do individual learning and voluntary material sharing affect cooperation and development?"
        if request.template == "006I"
        else "How does replacing half of Island E’s Gemma founders with Granite affect cooperation and survival?"
        if request.template == "006H"
        else "How do living ecosystems, seasonal scarcity and unequal resources affect survival, trade and development?"
        if request.template == "006G"
        else "How do personal goals, survival awareness, experience and slower aging affect development?"
        if request.template == "006F"
        else "How do accelerated generations, family care, inheritance and risky disputes change survival and cooperation?"
        if request.template in generations.STUDIES
        else "How do limited renewable stocks and survival pressure affect cooperation, well-being and mortality?"
        if request.template == "006C"
        else "How do voluntary conversation, personal ambitions and shared projects affect social ties, invention and travel relative to 006?"
        if request.template == "006B"
        else "Observe independent development in a shared environment.",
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

    if c.study in {community.DESIGN, survival.DESIGN, *generations.STUDIES.values()}:
        w.atlas["community"] = {}
        for i, key in enumerate(sorted(w.agents)):
            community.introduce(w, key, i % size)
    if c.study in generations.STUDIES.values():
        generations.initialize(w)
        if c.study in generations.AGENCY_STUDIES:
            w.atlas["generations"]["year_hours"] = agency.YEAR
            w.atlas["agency"] = {}
            writing.initialize(w)
            for key in sorted(w.agents):
                agency.introduce(w, key)
        if c.study in generations.DIALOGUE_STUDIES:
            w.atlas["dialogue"] = {}
            for key in sorted(w.agents):
                dialogue.introduce(w, key)
    if c.study in {survival.DESIGN, *generations.STUDIES.values()}:
        survival.initialize(w, c)
    if c.study in ecology.GUIDED:
        # Descendant IDs map back to founder slots via Experiment.model_for.
        w.atlas["founder_models"] = c.assignments.copy()
    if c.study in ecology.LEARNERS:
        w.atlas["learning"] = {}
    if c.study in ecology.STUDIES:
        ecology.initialize(w)
    if c.study in ecology.SCARCITY_STUDIES:
        scarcity.initialize(w)
    if c.study in ecology.CIVIC_STUDIES:
        civic.initialize(w)
    if c.study == ecology.LEGACY:
        w.atlas["continuity"] = {}
    if c.study in ecology.AID_STUDIES:
        w.atlas["aid"] = {"people": {}, "open": [], "losses": {}, "counts": {}}
    if c.study in ecology.EXPLICIT_STUDIES:
        w.atlas["explicit_resources"] = True
        coastal.initialize(w)
        for k in sorted(w.agents):
            kinship.introduce(w, k)
    if c.study in {
        "archipelago-v2/006",
        community.DESIGN,
        survival.DESIGN,
        *generations.STUDIES.values(),
    }:
        w.atlas["protocol"] = 2
        w.atlas["method_offers"] = {}
        w.atlas["next_round_size"] = c.population


def year_hours(a):
    return (
        a["generations"]["year_hours"]
        if "generations" in a
        else 24 * a["rules"]["aging_days"]
    )


def reserve_round(w, config):
    """Reserve the next scheduled hour before birthdays or arrivals can expand it."""
    a = w.atlas
    if "civic" in a:
        civic.sync(w)
    if "aid" in a:
        aid.close(w)
    if "survival" in a:
        survival.finish(w)
    if "ecology" in a and w.tick % 24 == 0:
        ecology.snapshot(w)
    if a.get("protocol") != 2:
        return
    tick = w.tick + 1
    if w.tick % config.decision_interval and "community" not in a:
        a["next_round_size"] = 0
        return
    year = year_hours(a)
    count = 0
    for k, person in w.agents.items():
        if k in a["deaths"] or a["passages"].get(k, {}).get("arrival", 0) > tick:
            continue
        if a.get("explicit_resources") and a["survival"]["people"][k]["sleep"] > 1:
            continue
        if w.tick % config.decision_interval and not community.replies(w, k, tick):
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
        or (
            p["owner"] in peers
            and p["location"] == loc
            and (
                p["stage"] == "proposed"
                or ("learning" in a and p["stage"] == "validated")
            )
        )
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
        if "learning" in a:
            projects = deepcopy(projects)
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


def guide_designs(local, rules):
    """006E projects use the registry for both the observation and decoder."""
    local["design_targets"] = sorted(rules["capabilities"])
    local["research"] = (
        "Design: choose target exactly from design_targets, supply a title and a test plan in message. "
        "Use idea for unsupported concepts. For test, assist, revise or produce, target the project ID. "
        "Test or assist at its site. Each attempt and production spend the listed materials. "
        "Revise a failed project. Produce a validated one. Teach or offer a learned method by title."
    )
    if "water transport" in rules["capabilities"]:
        spec = requirement(rules, "water transport")
        distance, cost = crossing(rules, local["artifacts"])
        local["boat"] = {
            "design_target": "water transport",
            "testing_effort": spec["effort"],
            "testing_skill": spec.get("skill"),
            "materials_per_test_or_production": spec["materials"],
            "travel": "After producing a boat, travel east or west from a beach.",
            "hours": distance,
            "food_and_water_each": cost,
        }


def design_target(target, title, allowed):
    """Normalize alternate spellings without overriding valid custom capabilities."""
    key = target.lower()
    if key in allowed:
        return key
    key = " ".join(key.replace("_", " ").replace("-", " ").split())
    if key in allowed:
        return key
    alias = ALIASES.get(key, key)
    if alias in allowed:
        return alias
    if "water transport" in allowed:
        if key in {
            "boats",
            "rafts",
            "canoe",
            "sailboat",
            "ship",
            "boatbuilding",
            "boat building",
            "watercraft",
            "sea travel",
            "water transport design",
        }:
            return "water transport"
        # A placeholder alone carries no evidence of a boat.
        if key in {
            "test",
            "coastal exploration",
            "site",
            "design",
            "unknown",
        } and re.search(
            r"\b(?:water[ _-]+transport(?:ation)?|boats?|rafts?|canoes?|sailboats?|watercraft)\b",
            title,
            re.IGNORECASE,
        ):
            return "water transport"
    return target


def crossing(rules, items):
    distance = rules["distance"] * (2 if rules["climate"] == "rough" else 1)
    return distance, ceil(distance / (24 if "preservation" in items else 12))


def choices(context):
    local = context["local"]
    peers = context["peers"]
    yield "idea", {"title": None, "message": None}
    yield (
        "design",
        {"title": None, "target": local.get("design_targets"), "message": None},
    )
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
    if (
        "ecology" not in context
        and "agriculture" in local["artifacts"]
        and local["terrain"] == "fields"
    ):
        yield "cultivate", {}
    yield "settle", {}
    yield "share_map", {"target": list(peers)}
    yield "dispute", {"target": context.get("family", {}).get("adults", list(peers))}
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
                    and i in context.get("family", {}).get("partners", peers)
                ]
            },
        )


def sight(w, k, event):
    a = w.atlas
    loc = w.agents[k].location
    if "generations" in a:
        generations.collect(w, k)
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
    if p.action in ecology.ARGS or (p.action == "cultivate" and "ecology" in w.atlas):
        return ecology.act(w, k, p, e)
    if p.action in writing.ARGS:
        return writing.act(w, k, p, e)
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
        if "scarcity" in a and verb in ("idea", "design"):
            fn = scarcity.identify(fn, p.title, p.message)
            if fn in g["capabilities"]:
                e["interpreted_as"] = fn
                verb = "design"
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
            reserved = project.get("reserved_wood", 0) if not learned else 0
            for item, units in sorted(spec["materials"].items()):
                remaining = (
                    a["minerals"].get(loc, 0)
                    if item == "mineral"
                    else stock.get(item, 0) + (reserved if item == "wood" else 0)
                )
                if remaining < units:
                    return "needs_" + item
            for item, units in spec["materials"].items():
                if item == "mineral":
                    a["minerals"][loc] -= units
                else:
                    if item == "wood" and reserved:
                        units -= reserved
                        e["used_donation"] = project.pop("reserved_wood")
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
                if "scarcity" in a:
                    scarcity.install(w, k, fn, e)
                e["artifact"] = fn
            else:
                if (
                    "community" in a
                    and verb == "assist"
                    and k not in project["contributors"]
                ):
                    project["effort"] += 1
                    e["assistance_bonus"] = 1
                project["effort"] += 1 + int("energy" in items)
                if "scarcity" in a and project["effort"] < project["required"]:
                    site = scarcity.site(w, loc)
                    if site["power"]:
                        site["power"] -= 1
                        project["effort"] += 1
                        e["power_used"] = 1
                        scarcity.count(site, "powered tests", 1)
                if k not in project["contributors"]:
                    project["contributors"].append(k)
                if project["effort"] >= project["required"]:
                    chance = 0.9 if "toolmaking" in items else 0.75
                    if "learning" in a:
                        chance = min(
                            0.95,
                            chance + 0.05 * learning.skill(w, k, project["function"]),
                        )
                        e["test_chance"] = chance
                    project["stage"] = (
                        "validated" if rng.random() < chance else "failed"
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
        distance, cost = crossing(g, items)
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
        if "generations" in a:
            if verb == "parent" and not generations.eligible(w, k, t):
                return "related"
            if verb in {"dispute", "contest", "yield_claim"} and other.age < 18:
                return "invalid_recipient"
            if verb in {"dispute", "contest"} and "truce" in person.pacts.get(t, {}):
                return "truce"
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
                w.tick - b["hour"] < year_hours(a) and set(pair) & set(b["parents"])
                for b in a["births"].values()
            ):
                return "too_soon"
            source = {"initiator": k, "partner": t, "random": rng.choice(pair)}[
                g["descent"]
            ]
            origin = a["origins"][source]

            def inherits_model(i):
                if "founder_models" not in a:
                    return True

                def tag(n):
                    return a["founder_models"][f"a{(n - 1) % a['size'] + 1:03}"]

                return tag(i) == tag(int(source[1:]))

            slot = next(
                (
                    f"a{i:03}"
                    for i in range(a["size"] + 1, 1000)
                    if f"a{i:03}" not in w.agents
                    and a["origins"][f"a{(i - 1) % a['size'] + 1:03}"] == origin
                    and inherits_model(i)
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
            if "generations" in a:
                generations.born(w, slot)
                if "dialogue" in a:
                    dialogue.introduce(w, slot)
                community.introduce(w, slot, int(slot[1:]) - 1)
                survival.introduce(w, slot)
                if "agency" in a:
                    agency.introduce(w, slot)
                    if a.get("explicit_resources"):
                        kinship.introduce(w, slot)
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
            if verb == "contest" and "generations" in a:
                generations.contest(w, pair, winner, e)
    return "accepted"


def accompany_parents(w, events):
    """A dependent follows a co-located parent walking away if neither stays."""
    a = w.atlas
    walks = {
        e["actor"]: e["location"]
        for e in events
        if e["outcome"] == "accepted"
        and (e.get("proposal") or {}).get("action") == "move"
    }
    for key, birth in sorted(a["births"].items()):
        child = w.agents[key]
        old = child.location
        if (
            key in a["deaths"]
            or child.age >= 18
            or any(w.agents[p].location == old for p in birth["parents"])
        ):
            continue
        for parent in birth["parents"]:
            dest = w.agents[parent].location
            if walks.get(parent) != old or dest not in w.sites[old].routes:
                continue
            child.location = dest
            event = {
                "tick": w.tick,
                "actor": key,
                "source": "environment",
                "trigger": "family",
                "origin": a["origins"][key],
                "location": old,
                "outcome": "accepted",
                "proposal": {
                    "action": "move",
                    "target": dest,
                    "summary": f"Accompanied {parent}",
                },
            }
            sight(w, key, event)
            community.record(w, event)
            yield event
            break


def clock(w):
    a = w.atlas
    if "scarcity" in a:
        scarcity.environment(w)
    if "survival" in a:
        survival.environment(w)
    if "ecology" in a:
        ecology.environment(w)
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
            if "community" in a:
                community.record(w, arrival)
            yield arrival
        if "generations" in a:
            generations.care(w, k)
        cause = survival.tick_person(w, k) if "survival" in a else None
        if (w.tick - a["births"].get(k, {}).get("hour", 0)) % (year_hours(a)) == 0:
            person.age += 1
            if person.age >= a["rules"]["lifespan"]:
                cause = "End of lifespan"
        if cause:
            yield death(w, k, cause)


def death(w, k, cause):
    a = w.atlas
    person = w.agents[k]
    event = {
        "tick": w.tick,
        "source": "environment",
        "origin": a["origins"][k],
        "trigger": "scheduled" if cause != "conflict" else "conflict",
        "actor": k,
        "outcome": "accepted",
    }
    if "scarcity" in a:
        cargo = a["scarcity"]["cargo"].pop(k, None)
        if cargo and k not in a["passages"]:
            person.inventory[cargo["item"]] += cargo["units"]
    if "generations" in a:
        generations.bequeath(w, k)
    if "survival" in a:
        a["survival"]["causes"][k] = {
            "cause": cause,
            "site": person.location,
            "hour": w.tick,
        }
    a["deaths"][k] = w.tick
    if "civic" in a:
        civic.retire(w, k)
    if "aid" in a:
        aid.loss(w, k)
    if "writing" in a:
        writing.drop(w, k)
    if "agency" in a:
        if len(a["deaths"]) == len(w.agents):
            a["extinct"] = True
        for witness, other in sorted(w.agents.items()):
            if witness not in a["deaths"] and other.location == person.location:
                agency.discover(w, witness)
    if a.get("protocol") == 2:
        for peer in list(person.pacts):
            w.agents[peer].pacts.pop(k, None)
        person.pacts.clear()
        a["disputes"] = [pair for pair in a["disputes"] if k not in pair]
        a["claims"] = {loc: owner for loc, owner in a["claims"].items() if owner != k}
        a["settlements"].pop(k, None)
    old = person.location
    person.location = "deceased"
    if a["passages"].pop(k, None):
        del w.sites[old]
    return dict(
        event,
        location=old,
        proposal={"action": "death", "summary": cause},
    )
