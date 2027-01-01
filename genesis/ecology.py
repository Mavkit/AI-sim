"""006G. Local populations and materials, with a deterministic seasonal clock."""

from random import Random
from typing import Literal

from . import coastal, learning, scarcity

DESIGN = "archipelago-ecology-v1/006G"
MIXED = "archipelago-ecology-v1/006H"
LEARNING = "archipelago-learning-v1/006I"
SCARCITY = "archipelago-scarcity-v1/006J"
EXPLICIT = "archipelago-resources-v1/006K"
AID = "archipelago-aid-v1/006L"
CIVIC = "archipelago-civic-v1/006M"
LEGACY = "archipelago-legacy-v1/006N"
CIVIC_STUDIES = {CIVIC, LEGACY}
AID_STUDIES = {AID, *CIVIC_STUDIES}
EXPLICIT_STUDIES = {EXPLICIT, *AID_STUDIES}
SCARCITY_STUDIES = {SCARCITY, *EXPLICIT_STUDIES}
LEARNERS = {LEARNING, *SCARCITY_STUDIES}
GUIDED = {MIXED, *LEARNERS}
STUDIES = {DESIGN, *GUIDED}
SEASONS = ("spring", "summer", "autumn", "winter")
SEA = ("fish", "crab", "shellfish")
GAME = ("deer", "rabbit", "boar", "bird")
DOMESTIC = ("chicken", "goat", "sheep")
ANIMALS = SEA + GAME + DOMESTIC
EDIBLE = ("berries", "fruit", "grain", "vegetables")
PLANTS = EDIBLE + ("herbs", "bamboo", "fibre")
CROPS = {"vegetables": 12, "grain": 20, "fruit": 30}
# Percentage of nominal abundance in each ecological zone, in island order.
PROFILES = {
    "A": ("Fertile fields · scarce metals", 180, 85, 90, 100, 35, 95),
    "B": ("Rich coast · limited farmland", 50, 200, 90, 90, 85, 110),
    "C": ("Forests and herbs · few minerals", 95, 85, 190, 100, 30, 90),
    "D": ("Fresh water and ore · little food", 55, 50, 80, 50, 180, 175),
    "E": ("Herds and precious ore · little water", 80, 75, 90, 185, 145, 55),
}
HABITATS = {
    "beach": {"fish": 20, "crab": 10, "shellfish": 14, "sand": 36, "bird": 5},
    "river": {"fish": 12, "clay": 18, "fibre": 9, "herbs": 5},
    "lake": {"fish": 15, "bird": 6, "clay": 10, "herbs": 5},
    "fields": {
        "grain": 15,
        "vegetables": 12,
        "rabbit": 8,
        "chicken": 8,
        "goat": 5,
        "sheep": 6,
        "fibre": 10,
        "deer": 4,
    },
    "forest": {
        "deer": 7,
        "rabbit": 8,
        "boar": 5,
        "bird": 6,
        "fruit": 12,
        "berries": 12,
        "herbs": 7,
        "bamboo": 10,
        "fibre": 10,
    },
    "mountain": {
        "stone": 40,
        "iron": 12,
        "copper": 12,
        "gold": 4,
        "coal": 15,
        "goat": 4,
        "boar": 3,
    },
}
BASIC = ("food", "wood", "water")
Verb = Literal[
    "fish",
    "hunt",
    "collect",
    "tame",
    "tend",
    "plant",
    "reap",
    "make",
    "list_trade",
    "take_trade",
    "cancel_trade",
]
ARGS = {
    v: {"target"}
    for v in (
        "fish",
        "hunt",
        "collect",
        "tame",
        "tend",
        "plant",
        "reap",
        "make",
        "take_trade",
    )
}
ARGS.update(list_trade={"title", "target"}, cancel_trade=set())
PROMPT = (
    " Local ecology shows stocks. Generic food is wild forage. Fishing, hunting and picking edible plants give food. "
    "Animal pairs breed. Removing the last pair risks local extinction. Check danger before hunting. "
    "Plant in fields with water, reap mature crops. Tame with food, tend local herds with water. "
    "Make listed products from materials. Food spoils every 48 hours unless preserved. "
    "list_trade offers one title item for one target item here. take_trade targets seller ID. "
    "Seasons last 30 hours. Fields support herds and crops. Herbs ease illness, wool or hides reduce exposure. "
    "Fibre makes rope for fishing nets. Metal plus fuel makes tools. Gold can be traded. Dried rations must be opened."
)


def season(tick):
    return SEASONS[(max(0, tick - 1) // 30) % 4]


def zone(w, loc):
    return w.atlas["ecology"]["zones"][loc]


def count(region, key, n=1):
    totals = region["totals"]
    totals[key] = totals.get(key, 0) + n


def initialize(w):
    a = w.atlas
    d = a["ecology"] = {
        "regions": {},
        "zones": {},
        "sites": {},
        "bags": {},
        "offers": {},
        "season": "spring",
        "history": [],
    }
    scale = a["rules"]["area"] * a["rules"]["resources"] / 1000
    for index, (g, home) in enumerate(sorted(a["homes"].items())):
        label, farm, marine, forest, herds, ore, water = list(PROFILES.values())[
            index % 5
        ]
        r = d["regions"][g] = {
            "profile": label,
            "fertility": farm,
            "totals": {},
            "losses": {},
        }
        tag = home.split("_")[1]
        for terrain, base in HABITATS.items():
            loc = terrain + "_" + tag
            d["zones"][loc] = g
            stock = w.sites[loc].stock
            for item in stock:
                factor = {"food": farm, "water": water, "wood": forest}[item]
                stock[item] = round(stock[item] * factor / 100)
            a["survival"]["capacity"][loc] = stock.copy()
            if terrain == "mountain":
                a["minerals"][loc] = round(a["minerals"][loc] * ore / 100)
            cap = {}
            for item, n in base.items():
                factor = (
                    marine
                    if item in SEA
                    else herds
                    if item in DOMESTIC
                    else forest
                    if item in ("herbs", "bamboo", "fibre")
                    else farm
                    if item in EDIBLE or item in GAME
                    else 300
                    if item == "gold" and index % 5 == 4
                    else ore
                )
                cap[item] = max(2, round(n * scale * factor / 100)) if scale else 0
            d["sites"][loc] = {
                "stock": cap.copy(),
                "capacity": cap,
                "herds": {},
                "plots": {},
            }
        r["initial"] = populations(d, g)
    snapshot(w)


def populations(d, g):
    result = {}
    for loc, s in d["sites"].items():
        if d["zones"][loc] != g:
            continue
        for species, n in s["stock"].items():
            if species in ANIMALS:
                result[species] = result.get(species, 0) + n
    return result


def snapshot(w):
    d = w.atlas["ecology"]
    row = {}
    for g, r in sorted(d["regions"].items()):
        pop = populations(d, g)
        row[g] = {
            "fish": pop.get("fish", 0),
            "wild": sum(pop.values()),
            "trees": sum(
                w.sites[l].stock.get("wood", 0)
                for l, z in d["zones"].items()
                if z == g and l.startswith("forest_")
            ),
        }
        for species, n in pop.items():
            if not n and r["initial"].get(species):
                r["losses"].setdefault(species, w.tick)
    d["history"] = (d["history"] + [{"hour": w.tick, "values": row}])[-31:]


def habitat(w, loc):
    if not loc.startswith("forest_"):
        return 1
    return w.sites[loc].stock["wood"] / max(
        1, w.atlas["survival"]["capacity"][loc]["wood"]
    )


def renew(w, loc, item, amount):
    if "scarcity" in w.atlas and amount:
        damage = scarcity.site(w, loc)["damage"]
        amount = max(1, round(amount * (100 - damage) / 100))
    # Modify only the standard renewable stocks of 006G.
    if item == "water" and season(w.tick) == "summer":
        return amount // 2
    if item == "food":
        if season(w.tick) == "winter":
            return amount // 3
        return round(amount * habitat(w, loc))
    return amount


def environment(w):
    a = w.atlas
    d = a["ecology"]
    current = d["season"] = season(w.tick)
    for seller, offer in list(d["offers"].items()):
        if (
            seller in a["deaths"]
            or w.agents[seller].location != offer["site"]
            or w.tick - offer["hour"] >= 48
        ):
            del d["offers"][seller]
    for loc, s in sorted(d["sites"].items()):
        r = d["regions"][zone(w, loc)]
        sky = a["survival"]["weather"][loc.split("_")[1]]
        for crop, plot in list(s["plots"].items()):
            if w.tick >= plot["ready"] + 24:
                del s["plots"][crop]
                count(r, "withered")
            elif (
                w.tick < plot["ready"]
                and w.tick % 6 == 0
                and (sky == "heat" or current == "winter")
            ):
                plot["yield"] = max(1, plot["yield"] - 1)
        if w.tick % 24:
            continue
        for kind, pen in sorted(s["herds"].items()):
            if w.tick - pen["tended"] > 24:
                pen["size"] -= 1
                count(r, "livestock lost")
                if not pen["size"]:
                    del s["herds"][kind]
            elif 2 <= pen["size"] < 8 and current != "winter":
                pen["size"] += 1
                count(r, "domestic births")
        for kind, n in sorted(s["stock"].items()):
            if kind not in ANIMALS + PLANTS:
                continue
            cap = round(s["capacity"][kind] * habitat(w, loc))
            if "scarcity" in a:
                cap = round(cap * (100 - scarcity.site(w, loc)["damage"]) / 100)
            if kind in PLANTS:
                rate = {"spring": 0.4, "summer": 0.3, "autumn": 0.2, "winter": 0}[
                    current
                ]
                s["stock"][kind] = min(cap, n + round(cap * rate))
                continue
            if not n:
                continue
            rng = Random(f"wild:{a['seed']}:{loc}:{kind}:{w.tick}")
            deaths = min(
                n,
                max(0, n - cap)
                + int(rng.random() < (0.35 if current == "winter" else 0.08)),
            )
            n -= deaths
            births = (
                max(0, min(cap - n, n // 2, max(1, n // 4)))
                if current != "winter"
                else 0
            )
            s["stock"][kind] = n + births
            count(r, "wild births", births)
            count(r, "natural deaths", deaths)
    if w.tick % 24:
        if a.get("explicit_resources"):
            coastal.environment(w)
        return
    # Each group can move only once per day. No repopulation from outside the island.
    for g, r in sorted(d["regions"].items()):
        for kind in ANIMALS:
            habitats = sorted(
                l
                for l, s in d["sites"].items()
                if zone(w, l) == g and kind in s["stock"]
            )
            if len(habitats) < 2:
                continue
            src = max(habitats, key=lambda l: d["sites"][l]["stock"][kind])
            dest = min(habitats, key=lambda l: d["sites"][l]["stock"][kind])
            source, target = d["sites"][src], d["sites"][dest]
            if source["stock"][kind] >= max(3, target["stock"][kind] + 2) and target[
                "stock"
            ][kind] < round(target["capacity"][kind] * habitat(w, dest)):
                source["stock"][kind] -= 1
                target["stock"][kind] += 1
                count(r, "migrations")
    if a.get("explicit_resources"):
        coastal.environment(w)
    if w.tick % 48 == 0:
        for k, p in sorted(w.agents.items()):
            if (
                k in a["deaths"]
                or k in a["passages"]
                or "preservation" in a["artifacts"].get(k, [])
                or (
                    "scarcity" in a
                    and "preservation" in scarcity.site(w, p.location)["built"]
                )
            ):
                continue
            lost = (p.inventory["food"] + 1) // 2
            p.inventory["food"] -= lost
            count(d["regions"][zone(w, p.location)], "spoiled food", lost)


def bag(w, k):
    return {**w.agents[k].inventory, **w.atlas["ecology"]["bags"].get(k, {})}


def change(w, k, item, n):
    store = (
        w.agents[k].inventory
        if item in BASIC
        else w.atlas["ecology"]["bags"].setdefault(k, {})
    )
    store[item] = store.get(item, 0) + n
    if not store[item] and item not in BASIC:
        del store[item]


RECIPES = {
    "herbal care": {"herbs": 1},
    "warm layer": {"wool": 1},
    "hide coat": {"leather": 1},
    "charcoal": {"wood": 1},
    "firewood": {"wood": 1},
    "brick": {"clay": 1, "firewood": 1},
    "glass": {"sand": 1, "coal": 1},
    "rope": {"fibre": 2},
    "timber": {"bamboo": 2},
    "stone shelter": {"stone": 2, "wood": 1},
    "brick shelter": {"brick": 2},
    "iron tools": {"iron": 1, "coal": 1},
    "copper tools": {"copper": 1, "charcoal": 1},
    "net": {"rope": 1, "wood": 1},
    "dry provisions": {"food": 2, "firewood": 1},
    "open provisions": {"dried": 1},
    "window shelter": {"glass": 1, "stone": 1},
}


def view(w, k):
    a = w.atlas
    d = a["ecology"]
    p = w.agents[k]
    loc = p.location
    s = d["sites"][loc]
    inv = bag(w, k)
    result = {
        "season": season(w.tick),
        "local": s["stock"],
        "materials": d["bags"].get(k, {}),
        "make": {
            name: needs
            for name, needs in RECIPES.items()
            if all(inv.get(i, 0) >= n for i, n in needs.items())
        },
        "offers": {
            seller: o
            for seller, o in sorted(d["offers"].items())
            if o["site"] == loc
            and seller != k
            and o["hour"] < w.tick
            and bag(w, seller).get(o["give"])
            and inv.get(o["want"])
        },
    }
    protected = "preservation" in a["artifacts"].get(k, [])
    if "scarcity" in a:
        protected = protected or "preservation" in scarcity.site(w, loc)["built"]
        if not protected:
            result["make"].pop("dry provisions", None)
        result["trade_goods"] = sorted(
            set(BASIC)
            | set(result["materials"])
            | set(result["local"])
            | set(result["make"])
            | {o["give"] for o in result["offers"].values()}
        )
        if scarcity.site(w, loc)["power"]:
            for metal in ("iron", "copper"):
                if inv.get(metal):
                    result["make"][metal + " tools"] = {metal: 1, "power": 1}
    if not protected:
        result["next_spoilage_hour"] = (w.tick // 48 + 1) * 48
    if s["stock"].get("boar"):
        result["danger"] = (
            "Boar tracks. Only hunting a boar risks injury after hour 24. Leave or choose another action to avoid it."
        )
    if loc.startswith("fields_"):
        result.update(
            plots=s["plots"],
            herds=s["herds"],
            fertility=d["regions"][zone(w, loc)]["fertility"],
        )
    if a.get("explicit_resources") and loc.startswith("beach_"):
        coastal.observe(w, k, result)
    if k in d["offers"]:
        result["listing"] = d["offers"][k]
    return result


def choices(ctx):
    v = ctx["ecology"]
    stock = v["local"]
    inv = ctx["self"]["inventory"]
    for verb, kinds in [
        ("fish", SEA),
        ("hunt", GAME + DOMESTIC),
        ("collect", tuple(sorted(set(stock) - set(ANIMALS)))),
    ]:
        targets = [i for i in kinds if stock.get(i)]
        if verb == "fish" and v.get("offshore"):
            targets.append("offshore_fish")
        yield verb, {"target": targets}
    if inv["food"]:
        yield (
            "tame",
            {
                "target": [
                    i
                    for i in DOMESTIC
                    if stock.get(i)
                    and v.get("herds", {}).get(i, {}).get("size", 0) < 8
                    and "herds" in v
                ]
            },
        )
    if "plots" in v:
        if inv["water"]:
            yield (
                "tend",
                {
                    "target": [
                        i
                        for i, h in sorted(v["herds"].items())
                        if ctx["hour"] - h["tended"] >= 12
                    ]
                },
            )
            if v["season"] != "winter":
                yield "plant", {"target": [i for i in CROPS if i not in v["plots"]]}
        yield (
            "reap",
            {
                "target": [
                    i
                    for i, h in sorted(v["plots"].items())
                    if ctx["hour"] >= h["ready"]
                ]
            },
        )
    yield "make", {"target": sorted(v["make"])}
    held = sorted(i for i, n in {**inv, **v["materials"]}.items() if n)
    if "listing" in v:
        yield "cancel_trade", {}
    else:
        yield (
            "list_trade",
            {
                "title": held,
                "target": v.get("trade_goods")
                or sorted(
                    set(BASIC)
                    | {i for needs in RECIPES.values() for i in needs}
                    | {"gold", "net", "iron tools", "copper tools"}
                ),
            },
        )
    yield "take_trade", {"target": list(v["offers"])}


def act(w, k, p, e):
    a = w.atlas
    if "ecology" not in a:
        return "disabled"
    d = a["ecology"]
    person = w.agents[k]
    loc = person.location
    v = view(w, k)
    context = {"self": {"inventory": person.inventory}, "ecology": v, "hour": w.tick}
    verb, t = p.action, p.target
    if verb == "cultivate":
        t = next((i for i in CROPS if i not in v.get("plots", {})), None)
        verb = "plant"
    if not any(
        op == verb
        and all(
            (t if field == "target" else p.title) in values
            for field, values in fields.items()
        )
        for op, fields in choices(context)
    ):
        return "unavailable"
    s = d["sites"][loc]
    r = d["regions"][zone(w, loc)]
    stock = s["stock"]
    assets = a["artifacts"].get(k, [])
    inv = bag(w, k)
    health = a["survival"]["people"][k]
    if verb == "fish" and t == "offshore_fish":
        bonus = int(bool(inv.get("net") or person.skill == "fishing")) + learning.bonus(
            w, k, verb
        )
        return coastal.fish(w, k, e, bonus)
    if verb in ("fish", "hunt", "collect"):
        if t == "boar" and w.tick > 24:
            rng = Random(f"boar:{a['seed']}:{w.tick}:{k}")
            if rng.random() < (0.08 if "defense" in assets else 0.25):
                hurt = min(8, health["health"] - 1)
                health["health"] -= hurt
                e["injury"] = hurt
                count(r, "boar encounters")
                a["agency"][k]["fear"] = max(60, a["agency"][k]["fear"])
                return "escaped_boar"
        tools = (
            inv.get("iron tools") or inv.get("copper tools") or "toolmaking" in assets
        )
        n = min(
            stock[t],
            1
            + int(verb == "fish" and bool(inv.get("net") or person.skill == "fishing"))
            + int(verb == "collect" and bool(tools))
            + learning.bonus(w, k, verb),
        )
        stock[t] -= n
        edible = t in ANIMALS + EDIBLE
        product = "food" if edible else t
        units = n * (2 if t in ("deer", "boar", "goat", "sheep") else 1)
        change(w, k, product, units)
        if t in ("deer", "boar", "goat", "sheep"):
            change(w, k, "leather", 1)
        e.update(harvest=units, product=product, taken=n)
        count(r, "taken " + t, n)
    elif verb == "tame":
        stock[t] -= 1
        change(w, k, "food", -1)
        h = s["herds"].setdefault(t, {"size": 0, "tended": w.tick})
        h["size"] += 1
        count(r, "domesticated")
    elif verb == "tend":
        h = s["herds"][t]
        change(w, k, "water", -1)
        h["tended"] = w.tick
        product = "wool" if t == "sheep" else "food"
        change(w, k, product, h["size"])
        e.update(product=product, harvest=h["size"])
        count(r, "herd yield", h["size"])
    elif verb == "plant":
        change(w, k, "water", -1)
        size = max(1, round(4 * r["fertility"] / 100)) + 2 * int(
            "agriculture" in assets or person.skill == "farming"
        )
        if "scarcity" in a:
            land = scarcity.site(w, loc)
            size = max(1, round(size * (100 - land["damage"]) / 100))
            if "irrigation" in land["built"]:
                size += 3
                count(r, "irrigated plots")
            land["pressure"] += 2
        s["plots"][t] = {"ready": w.tick + CROPS[t], "yield": size, "owner": k}
        count(r, "planted")
    elif verb == "reap":
        units = s["plots"].pop(t)["yield"]
        change(w, k, "food", units)
        e.update(product="food", harvest=units)
        count(r, "harvested crops", units)
    elif verb == "make":
        for item, n in v["make"][t].items():
            if item == "power":
                site = scarcity.site(w, loc)
                site["power"] -= n
                scarcity.count(site, "powered tools", n)
                e["power_used"] = n
            else:
                change(w, k, item, -n)
        if t == "herbal care":
            health["illness"] = max(0, health["illness"] - 12)
        elif t in ("hide coat", "warm layer"):
            health["exposure"] = max(0, health["exposure"] - 30)
        elif t.endswith("shelter"):
            shelters = a["survival"]["shelters"]
            if loc not in shelters:
                shelters.append(loc)
        elif t == "timber":
            change(w, k, "wood", 1)
        elif t == "dry provisions":
            change(w, k, "dried", 1)
        elif t == "open provisions":
            change(w, k, "food", 2)
        else:
            change(w, k, t, 1)
        count(r, "made " + t)
    elif verb == "list_trade":
        if p.title == t:
            return "same_goods"
        d["offers"][k] = {"site": loc, "hour": w.tick, "give": p.title, "want": t}
    elif verb == "cancel_trade":
        del d["offers"][k]
    elif verb == "take_trade":
        offer = d["offers"][t]
        if w.agents[t].location != loc or t in a["deaths"]:
            return "seller_absent"
        for item, owner, recipient in [(offer["give"], t, k), (offer["want"], k, t)]:
            change(w, owner, item, -1)
            change(w, recipient, item, 1)
        e["barter"] = d["offers"].pop(t)
        count(r, "trades")
    if (
        verb in {"tame", "hunt", "fish"}
        and not stock[t]
        and not populations(d, zone(w, loc))[t]
    ):
        r["losses"].setdefault(t, w.tick)
    return "accepted"
