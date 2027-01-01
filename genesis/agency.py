"""006F private motivations and learned experience. No action is selected here."""

import re
from math import ceil
from random import Random

from . import aid, writing

DESIGN = "archipelago-agency-v1/006F"
DAYS = 5
YEAR = DAYS * 24
HOURS = 200 * YEAR
INTERVAL = 4
PROMPT = (
    " A biological year takes 120 hours. Your name and ID are always in self and id. "
    "Speak only as yourself. Match the action, resource, location and recipient to what you actually choose. "
    "Moving does not gather supplies. Read personal.immediate. Motivation scores out of 100 describe impulses, never orders. "
    "You have no assigned mission. Weigh your own motives and immediate danger. You can take risks, refuse, or change your mind. "
    "On a scheduled turn choose a personal goal, keep it, replace it or set goal to 'none' to abandon it. "
    "Let experience shape your decisions. Previous agreements, family teachings and other people's plans do not bind you. "
    "Act on a promise if you wish. Use agree or refuse on an invitation by sender ID, words alone have no effect. "
    "Only adults act. A family pact permits parenthood. Children need supplies until 18. Heirs can collect belongings locally. "
    "Conflict can kill. Death is permanent. On reply turns rest means silence only."
    + writing.PROMPT
)


def introduce(w, k):
    p = w.agents[k]
    p.goal = p.ambition = ""
    t = p.traits
    slot = (
        (int(k[1:]) - 1) % (w.atlas["size"] // len(w.atlas["homes"]))
        if k not in w.atlas["births"]
        else k
    )
    rng = Random(f"motives:{w.atlas['seed']}:{slot}")
    traits = {
        "survival": 1 - t["risk_tolerance"],
        "comfort": t["emotional_stability"],
        "belonging": t["sociability"],
        "security": t["conscientiousness"],
        "curiosity": t["curiosity"],
        "attachment": t["empathy"],
        "family": rng.random(),
        "purpose": t["ambition"],
        "autonomy": 1 - t["agreeableness"],
    }
    w.atlas["agency"][k] = {
        "motives": {name: round(weight * 100) for name, weight in traits.items()},
        "goals": [],
        "memories": [],
        "teachings": [],
        "resources": {},
        "losses": [],
        "grief": 0,
        "fear": 0,
        "regret": 0,
        "danger": False,
    }


def goal(w, k, text, event):
    if not text or not text.strip():
        return
    p = w.agents[k]
    selected = "" if text.strip().casefold() == "none" else text.strip()
    if p.goal == selected:
        return
    state = w.atlas["agency"][k]
    p.goal = selected
    event["goal_change"] = selected
    state["goals"] = (state["goals"] + [{"hour": w.tick, "goal": selected}])[-10:]


def discover(w, k):
    """Only local witnesses or visitors to a recorded death site learn the loss."""
    a = w.atlas
    p = w.agents[k]
    state = a["agency"][k]
    for other, d in sorted(a["survival"]["causes"].items()):
        if d["site"] != p.location or d["hour"] < a["births"].get(k, {}).get("hour", 0):
            continue
        if other in state["losses"]:
            continue
        state["losses"].append(other)
        if "aid" in a:
            aid.bereaved(w, k, other)
        family = (
            other in a["births"].get(k, {}).get("parents", [])
            or other in a["generations"]["children"][k]
            or "family" in p.pacts.get(other, {})
        )
        bond = p.bonds.get(other)
        closeness = max(0, bond.affinity) if bond else 0
        if a.get("explicit_resources"):
            closeness = max(
                closeness, a["generations"]["relationships"][k]["ties"].get(other, 0)
            )
        grief = min(
            100, 10 + closeness + int(family) * 45 + state["motives"]["attachment"] // 4
        )
        state["grief"] = min(100, state["grief"] + grief)
        state["fear"] = min(100, state["fear"] + 25)
        loss = {
            "hour": w.tick,
            "lost": other,
            "name": w.agents[other].name,
            "cause": d["cause"],
            "site": p.location,
            "died": d["hour"],
            "family": family,
            "affinity": bond.affinity if bond else 0,
        }
        if d["cause"] in ("dehydration", "starvation"):
            item = "water" if d["cause"] == "dehydration" else "food"
            if p.inventory[item]:
                loss["spare_when_discovered"] = item
                if d["hour"] == w.tick:
                    state["regret"] = min(
                        100, state["regret"] + state["motives"]["attachment"] // 2
                    )
        remember(state, loss)


def remember(state, note):
    state["memories"] = (state["memories"] + [note])[-10:]


def learn(w, k):
    """Children observe nearby parents. They inherit examples, never obligations."""
    a = w.atlas
    child = w.agents[k]
    teachings = a["agency"][k]["teachings"]
    for parent in a["births"].get(k, {}).get("parents", []):
        adult = w.agents[parent]
        if adult.location != child.location or parent in a["deaths"]:
            continue
        for method in a["methods"].get(parent, []):
            learned = a["methods"].setdefault(k, [])
            if method not in learned:
                learned.append(method)
                a["taught"].setdefault(k, {})[method] = parent
        examples = [
            ("tradition", terms["tradition"])
            for _, terms in sorted(adult.pacts.items())
            if "tradition" in terms
        ]
        for event in adult.memories[-2:]:
            if (
                event.get("outcome") == "accepted"
                and event.get("location") == child.location
                and event["tick"] >= a["births"][k]["hour"]
            ):
                act = event["proposal"]
                if act["action"] in {
                    "gather",
                    "settle",
                    "give",
                    "produce",
                    "cultivate",
                    "assist",
                    "teach",
                }:
                    examples.append(
                        ("practice", act["action"] + " " + (act.get("resource") or ""))
                    )
        for kind, value in examples:
            lesson = {"from": parent, kind: value.strip()}
            if lesson not in teachings:
                teachings.append(lesson)
    del teachings[:-8]


def clock(w):
    a = w.atlas
    for k, state in sorted(a["agency"].items()):
        if k in a["deaths"] or k in a["passages"]:
            continue
        p = w.agents[k]
        state["grief"] = max(0, state["grief"] - 1)
        state["fear"] = max(0, state["fear"] - 2)
        state["regret"] = max(0, state["regret"] - 1)
        if state.get("last_site") != p.location:
            discover(w, k)
            state["last_site"] = p.location
        if p.age < 18:
            learn(w, k)
        state["resources"][p.location] = {
            "hour": w.tick,
            "stock": dict(w.sites[p.location].stock),
        }
        v = a["survival"]["people"][k]
        if a.get("explicit_resources"):
            state["resources"][p.location]["wild"] = dict(
                a["ecology"]["sites"][p.location]["stock"]
            )
        danger = {
            name: amount
            for name, amount in {
                **p.needs,
                "fatigue": v["fatigue"],
                "exposure": v["exposure"],
                "illness": min(100, v["illness"] * 2),
            }.items()
            if amount >= 85
        }
        if danger:
            state["fear"] = max(state["fear"], max(danger.values()) - 25)
        if danger and not state["danger"]:
            remember(state, {"hour": w.tick, "danger": danger, "site": p.location})
        state["danger"] = bool(danger)


def feeling(value):
    return next(
        label
        for limit, label in [
            (25, "comfortable"),
            (50, "noticeable"),
            (70, "uncomfortable"),
            (85, "urgent"),
            (95, "desperate"),
            (100, "extreme"),
        ]
        if value <= limit
    )


def view(w, k, ctx):
    a = w.atlas
    state = a["agency"][k]
    p = w.agents[k]
    v = ctx["survival"]
    life = a["community"][k]
    # Immediate risks remain visible even to people who tolerate risk.
    signals = {
        "hunger": p.needs["food"],
        "thirst": p.needs["water"],
        "fatigue": v["fatigue"],
        "exposure": v["exposure"],
        "illness": min(100, v["illness"] * 2),
    }
    risk = max(*signals.values(), 100 - v["health"])
    pressure = {
        "survival": risk,
        "comfort": max(v["fatigue"], v["exposure"]),
        "belonging": life["loneliness"],
        "security": 50 * sum(p.inventory[i] == 0 for i in ("food", "water")),
        "curiosity": life["curiosity"],
        "attachment": max(state["grief"], life["belonging"]),
        "family": max(0, 100 - 25 * len(a["generations"]["children"][k])),
        "purpose": 100 - v["achievement"],
        "autonomy": p.frustration,
    }
    weights = {
        key: round(base * (0.3 + 0.007 * pressure[key]))
        for key, base in state["motives"].items()
    }
    weights["survival"] = max(weights["survival"], round(risk**2 / 100))
    flags = {name: feeling(value) for name, value in signals.items() if value > 25}
    damage = (
        4 * (signals["thirst"] == 100)
        + 2 * (signals["hunger"] == 100)
        + int(v["fatigue"] == 100)
        + int(v["exposure"] == 100)
        + 2 * (v["illness"] >= 50)
    )
    danger = {
        "sensations": flags,
        "urgent": risk > 70,
        "health": v["health"],
        "damage_per_hour_at_current_levels": damage,
    }
    if damage and v["health"]:
        danger["hours_to_death_if_unchanged"] = ceil(v["health"] / damage)
    for item, rate in (
        ("water", 3 + int(v["weather"] == "heat" and not v["sheltered"])),
        ("food", 2),
    ):
        if not p.inventory[item]:
            danger[item + "_hours_to_critical_without_supply"] = ceil(
                (100 - p.needs[item]) / rate
            )
    memory = state["resources"]
    routes = ctx["site"]["routes"]
    useful = sorted(
        (loc for loc in memory if loc != p.location),
        key=lambda loc: (loc not in routes, -memory[loc]["hour"], loc),
    )[:5]
    return {
        "immediate": danger,
        "motivation_now": weights,
        "fear": state["fear"],
        "regret": state["regret"],
        "visible_distress": [
            peer for peer in ctx["peers"] if a["agency"][peer]["danger"]
        ],
        "grief": state["grief"],
        "goal_history": state["goals"][-3:],
        "experiences": state["memories"][-4:],
        "learned_at_home": state["teachings"][-4:],
        "last_seen": {loc: memory[loc] for loc in useful},
        "possible_sources_on_adjacent_routes": {
            loc: {
                "river": "water",
                "lake": "water, food",
                "forest": "wood, food",
                "mountain": "wood",
                "fields": "food",
                "beach": "food, wood",
            }.get(loc.split("_")[0], "unknown")
            for loc in routes
        },
    }


def classify(title, target, allowed):
    """Prefer unambiguous watercraft titles over conflicting default categories."""
    if (
        "water transport" in allowed
        and re.search(
            r"\b(boats?|canoes?|rafts?|water[ _-]+transport(?:ation)?|sailboats?|watercraft|coastal hull)\b",
            title,
            re.IGNORECASE,
        )
        and not re.search(
            r"\b(rack|farm|shelter|map|dock|repair|signal|storage|irrigation)\b",
            title,
            re.IGNORECASE,
        )
    ):
        return "water transport"
    return target
