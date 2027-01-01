"""006C. Hourly simulated needs, local ecology and observer summaries."""

from random import Random

from . import aid, ecology, kinship, recovery

DESIGN = "archipelago-survival-v1/006C"
PROMPT = (
    " In this world deprivation can kill. Read survival and local stock before choosing. "
    "Food and water in your inventory are used automatically at 50 need. "
    "Gather up to three units per action, farm, trade, or ask for help. "
    "Look for water at rivers and lakes. Rest sleeps and treats illness with one spare water. "
    "Settle builds communal shelter at this site. Storms cause exposure. "
    "Balance safety with your goals, relationships, freedom and enjoyment."
)
# Percent of reference stocks retained per terrain. Each island specializes in
# one renewable resource. Depleted sites recover only up to their own ceiling.
BASE = {"food": 10, "water": 14, "wood": 6}
RENEW = {"food": 7, "water": 9, "wood": 3}


def introduce(w, key):
    w.atlas["survival"]["people"][key] = {
        "health": 100,
        "fatigue": 0,
        "illness": 0,
        "exposure": 0,
        "happiness": 0,
        "achievement": 0,
        "leisure": 50,
        "meals": 0,
        "drinks": 0,
        "sleep": 0,
    }


def initialize(w, c):
    s = w.atlas["survival"] = {
        "sleep_hours": c.decision_interval,
        "people": {},
        "capacity": {},
        "renewed": {},
        "shelters": [],
        "weather": {},
        "causes": {},
        "days": [],
    }
    for key in w.agents:
        introduce(w, key)
    for i, (_, home) in enumerate(sorted(w.atlas["homes"].items())):
        coast = home.split("_")[1]
        s["weather"][coast] = "fair"
        for loc, site in w.sites.items():
            if not loc.endswith("_" + coast):
                continue
            for j, item in enumerate(BASE):
                if item in site.stock:
                    factor = (1.4, 0.75, 1.0, 1.15, 0.9)[(i + 2 * j) % 5]
                    site.stock[item] = round(
                        site.stock[item] * BASE[item] * factor / 100
                    )
            s["capacity"][loc] = dict(site.stock)
            s["renewed"][loc] = dict.fromkeys(site.stock, 0)
    finish(w)


def weather(w, loc):
    return w.atlas["survival"]["weather"].get(loc.split("_")[-1], "at sea")


def environment(w):
    s = w.atlas["survival"]
    if (w.tick - 1) % 24 == 0:
        climate = w.atlas["rules"]["climate"]
        for coast in sorted(s["weather"]):
            roll = Random(f"weather:{w.atlas['seed']}:{coast}:{w.tick}").random()
            s["weather"][coast] = (
                "storm"
                if roll < (0.45 if climate == "rough" else 0.2)
                else "heat"
                if roll > (0.55 if climate == "dry" else 0.82)
                else "fair"
            )
    if w.tick % 24 == 0:
        for loc, capacity in s["capacity"].items():
            stock = w.sites[loc].stock
            for item, cap in capacity.items():
                rate = RENEW[item]
                if item == "water":
                    rate = {"storm": 16, "heat": 3}.get(weather(w, loc), rate)
                amount = max(0, min(cap - stock[item], max(1, round(cap * rate / 100))))
                if "ecology" in w.atlas:
                    amount = ecology.renew(w, loc, item, amount)
                stock[item] += amount
                s["renewed"][loc][item] += amount


def sheltered(w, loc):
    return loc in w.atlas["survival"]["shelters"] or (
        loc in w.commons and w.commons[loc].built_at is not None
    )


def tick_person(w, key):
    """Return the cause of death, if any. Voyage provisions cover passage."""
    p = w.agents[key]
    v = w.atlas["survival"]["people"][key]
    trip = key in w.atlas["passages"]
    sky = weather(w, p.location)
    covered = sheltered(w, p.location)
    for item, rate, stat in (
        ("food", 2, "meals"),
        ("water", 3 + int(sky == "heat" and not covered), "drinks"),
    ):
        if trip:
            continue
        p.needs[item] = min(100, p.needs[item] + rate)
        if p.needs[item] >= 50 and p.inventory[item]:
            p.inventory[item] -= 1
            p.needs[item] -= 50
            v[stat] += 1
    asleep = v["sleep"] > 0 or (p.age < 18 and w.tick % 24 < 8)
    v["sleep"] = max(0, v["sleep"] - 1)
    v["fatigue"] = max(0, min(100, v["fatigue"] + (-14 if asleep else 3)))
    v["exposure"] = max(
        0, min(100, v["exposure"] + (5 if sky == "storm" and not covered else -4))
    )
    for name in ("leisure", "achievement"):
        v[name] = max(0, v[name] - 1)
    stressed = max(v["exposure"], v["fatigue"], *p.needs.values()) >= 85
    if w.atlas.get("explicit_resources"):
        recovery.tick(w, key, v, asleep, stressed)
    elif stressed:
        v["illness"] = min(100, v["illness"] + 2)
    elif asleep:
        v["illness"] = max(0, v["illness"] - 2)
    damage = {
        "dehydration": 4 * int(p.needs["water"] == 100 and not trip),
        "starvation": 2 * int(p.needs["food"] == 100 and not trip),
        "exhaustion": int(v["fatigue"] == 100),
        "exposure": int(v["exposure"] == 100),
        "illness": 2 * int(v["illness"] >= 50),
    }
    healing = int(not stressed and (asleep or covered) and not any(damage.values()))
    v["health"] = min(100, max(0, v["health"] + healing - sum(damage.values())))
    if not v["health"]:
        return max(damage, key=damage.get)


def observe(w, key):
    p = w.agents[key]
    s = w.atlas["survival"]
    return {
        **s["people"][key],
        "weather": weather(w, p.location),
        "sheltered": sheltered(w, p.location),
        "local_capacity": s["capacity"].get(p.location, {}),
        "guide": "0–100. High health and happiness are good. Fatigue, illness, hunger, thirst and exposure are risks. Sleep before exhaustion. Food +2 and thirst +3 hourly, +4 in open heat. Critical needs at 100 damage health. Illness at 50 damages health. Sleep in safety to heal.",
    }


def record(w, event):
    if event["outcome"] != "accepted" or event["trigger"] == "reply":
        return
    if event.get("birth") and event["birth"] not in w.atlas["survival"]["people"]:
        introduce(w, event["birth"])
    s = w.atlas["survival"]
    key = event["actor"]
    p = w.agents[key]
    v = s["people"][key]
    action = event["proposal"]["action"]
    if action == "rest":
        v["sleep"] = min(8, w.atlas["survival"]["sleep_hours"])
        v["leisure"] = min(100, v["leisure"] + 40)
        if w.atlas.get("explicit_resources"):
            v["sleep_kind"] = "rest"
        if v["illness"] and p.inventory["water"] > int(
            bool(w.atlas.get("explicit_resources"))
        ):
            p.inventory["water"] -= 1
            v["illness"] = max(0, v["illness"] - 40)
            event["treatment_water"] = 1
    if action == "settle" and p.location not in s["shelters"]:
        s["shelters"].append(p.location)
    if action in {
        "gather",
        "work",
        "fulfill",
        "cultivate",
        "give",
        "teach",
        "assist",
        "produce",
        "settle",
        "accept",
        "design",
        "test",
        "found",
        "contribute",
    } or event.get("discovered"):
        v["achievement"] = min(100, v["achievement"] + 20)
    if action in {"produce", "settle", "teach", "assist", "cultivate"}:
        v["achievement"] = min(100, v["achievement"] + 25)


def finish(w):
    """Compute satisfaction after all events, with no access to other minds."""
    a = w.atlas
    s = a["survival"]
    if a.get("explicit_resources"):
        recovery.bedtime(w)
    living = []
    for key, p in w.agents.items():
        v = s["people"][key]
        if key in a["deaths"]:
            v["health"] = v["happiness"] = 0
            continue
        living.append(key)
        life = a["community"][key]
        friendship = any(
            b.trust >= 15 and b.affinity >= 15 and other not in a["deaths"]
            for other, b in p.bonds.items()
        )
        security = 25 * sum(
            (
                p.inventory["food"] > 0,
                p.inventory["water"] > 0,
                sheltered(w, p.location),
                v["exposure"] < 50,
            )
        )
        freedom = (
            100
            - 50 * int(any(key in pair for pair in a["disputes"]))
            - min(50, p.frustration)
        )
        v["happiness"] = round(
            0.20 * v["health"]
            + 0.15 * (100 - max(p.needs.values()))
            + 0.10 * (100 - v["fatigue"])
            + 0.10 * security
            + 0.10 * freedom
            + 0.10 * life["belonging"]
            + 0.05 * (100 - life["loneliness"])
            + 0.05 * 100 * friendship
            + 0.10 * v["achievement"]
            + 0.05 * v["leisure"]
        )
        if a.get("explicit_resources"):
            v["happiness"] = min(100, v["happiness"] + kinship.finish(w, key))
        if "aid" in a:
            v["happiness"] = max(0, min(100, v["happiness"] + aid.mood(w, key)))
    if w.tick % 24 == 0:
        samples = {}
        for scope, home in [("", ""), *sorted(a["homes"].items())]:
            ids = [
                k
                for k in living
                if not scope or w.agents[k].location.endswith(home[5:])
            ]
            samples[scope] = {
                "population": len(ids),
                **{
                    field: round(sum(s["people"][k][field] for k in ids) / len(ids), 1)
                    if ids
                    else None
                    for field in ("happiness", "health")
                },
            }
        s["days"] = (s["days"] + [{"tick": w.tick, "samples": samples}])[-31:]
