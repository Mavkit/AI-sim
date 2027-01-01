"""006J. Interpret residents' proposals privately. Only built works have effects."""

import re

BASIC = ("water", "food", "wood")
WORKS = (
    "rain catchment",
    "well",
    "irrigation",
    "forestry",
    "preservation",
    "storehouse",
    "renewable power",
    "freight",
)
RESEARCH = (
    "You may propose an invention in your own words. For design give its purpose in target, "
    "a title and a concrete test in message. An idea with a recognizable method can also become a project. "
    "At the project site test your design or assist another by project ID. Each attempt costs materials. "
    "Revise failures. Produce validated projects. Methods can be taught. Local works are shared."
)

# Order matters for overlapping terms such as a catchment feeding an irrigation ditch.
PATTERNS = (
    (
        "irrigation",
        r"irrigat\w*|water(?:ing)? (?:the )?(?:fields?|crops?|plants?)|drip lines?|farm canals?",
    ),
    (
        "forestry",
        r"reforest\w*|afforest\w*|tree (?:farm|nursery|planting|plantation)|(?:re)?plant\w* (?:new )?(?:trees?|saplings?)|sustainable forestry",
    ),
    (
        "rain catchment",
        r"rain(?:water)? (?:barrels?|tanks?|catch\w*|collect\w*|harvest\w*|traps?|storage)|(?:catch|collect|harvest|capture|store)\w* (?:the )?rain(?:water)?|cisterns?|rainwater systems?|rainwater harvesting",
    ),
    (
        "well",
        r"(?:water|deep|village|dig|dug|build|construct|a) wells?|groundwater|ground water|boreholes?|wells|well (?:digging|shaft|pump|construction)",
    ),
    (
        "preservation",
        r"(?:dry|cur|smok|salt|preserv)\w* (?:the )?(?:meat|fish|food|fruit|provisions)|(?:food|fish|meat|fruit) (?:preserv\w*|dry\w*|smok\w*|salting)|smokehouses?|dehydrator\w*|drying racks?|cold storage",
    ),
    (
        "renewable power",
        r"renewable (?:power|energy)|wind mills?|windmills?|waterwheels?|solar (?:power|panels?|energy)|wind (?:power|energy|turbines?)|hydropower|tidal power",
    ),
    (
        "freight",
        r"freight|cargo|pack frames?|wagons?|carts?|sleds?|wheelbarrows?|(?:haul|transport|carry|ship)\w* (?:the )?(?:goods|supplies|resources|timber|materials|wood|water|food)",
    ),
    (
        "storehouse",
        r"warehouses?|granaries|granary|storehouses?|storage sheds?|food storage|(?:shared|common|communal|community|public|bulk|village) (?:food |supply )?(?:stores?|storage|stockpile|depot)",
    ),
    (
        "water transport",
        r"boats?|rafts?|canoes?|sailboats?|watercraft|ships?|water transport",
    ),
)


def identify(target, title, message):
    # Interpret the stated device first. A passing reference to another tool
    # in the proposed test should not replace the invention.
    for part in (title, target or "", message):
        text = " ".join(re.sub(r"[^a-z]+", " ", part.lower()).split())
        text = text.replace("rain water", "rainwater").replace(
            "water wheel", "waterwheel"
        )
        if text in WORKS:
            return text
        if text.startswith("well ") and "water" in text:
            return "well"
        for name, pattern in PATTERNS:
            if re.search(r"\b(?:" + pattern + r")\b", text):
                return name
    return target or ""


def initialize(w):
    a = w.atlas
    capabilities = a["rules"]["capabilities"]
    # A vague energy label must not provide a permanent free effort bonus.
    capabilities.pop("energy", None)
    for name in WORKS:
        capabilities.setdefault(name, 2)
    a["scarcity"] = {
        "sites": {
            loc: {
                "built": {},
                "water": 0,
                "ground": 12,
                "power": 0,
                "damage": 0,
                "pressure": 0,
                "trees": [],
                "stores": {},
                "totals": {},
            }
            for loc in sorted(a["ecology"]["sites"])
        },
        "cargo": {},
    }


def site(w, loc):
    return w.atlas["scarcity"]["sites"][loc]


def count(s, what, n):
    s["totals"][what] = s["totals"].get(what, 0) + n


def install(w, k, name, e):
    loc = w.agents[k].location
    s = site(w, loc)
    if name in WORKS and name != "freight" and name not in s["built"]:
        s["built"][name] = {"hour": w.tick, "builder": k}
        e["installed"] = name
    if name == "freight":
        count(s, "cargo carriers made", 1)
    if name in WORKS:
        methods = w.atlas["methods"].setdefault(k, [])
        if name not in methods:
            methods.append(name)


def view(w, k, peers=()):
    person = w.agents[k]
    loc = person.location
    inv = person.inventory
    s = site(w, loc)
    works = sorted(s["built"])
    result = {"works": works, "land_damage": s["damage"]}
    options = {}
    if "well" in works:
        result["groundwater"] = s["ground"]
        if s["ground"]:
            options["draw water"] = "Pump up to 4 water, or 6 with local power"
    if "rain catchment" in works:
        result["collected_rain"] = s["water"]
        if s["water"]:
            options["take rain"] = "Take up to 4 stored water"
    if "forestry" in works:
        result["forestry_use"] = (
            "Saplings require forest land. A known method can be produced at a forest."
        )
        result["saplings_ready"] = s["trees"]
        if loc.startswith("forest_") and inv["water"] and len(s["trees"]) < 4:
            options["plant trees"] = (
                "Spend 1 water. Restore up to 6 wood after 24 hours."
            )
    if "renewable power" in works:
        result["power"] = s["power"]
        result["power_use"] = (
            "Each charge can help one test, pump or replace fuel in metal tool production"
        )
    if "irrigation" in works:
        result["crop_bonus"] = (
            "Field plots here yield more with the same water. Produce the method in fields to irrigate."
        )
    if "preservation" in works:
        result["preserved"] = "Food kept here is protected from spoilage"
    if "storehouse" in works:
        result["shared"] = s["stores"].copy()
        for item in BASIC:
            if inv[item] and sum(s["stores"].values()) < 60:
                options["store " + item] = "Donate up to 3 units to local stores"
            if s["stores"].get(item):
                options["take " + item] = "Withdraw up to 3 shared units"
    cargo = w.atlas["scarcity"]["cargo"].get(k)
    if cargo:
        result["cargo"] = cargo.copy()
        options["unload"] = "Return cargo to personal inventory for use or trade"
        for peer in peers:
            if (
                peer != k
                and peer not in w.atlas["deaths"]
                and w.agents[peer].location == loc
            ):
                options["deliver " + peer] = "Give this resident the full shipment"
    elif "freight" in w.atlas["artifacts"].get(k, []):
        for item in BASIC:
            if inv[item]:
                options["load " + item] = (
                    "Pack up to 8 units for transport. Unavailable for personal use until unloaded."
                )
    if options:
        result["use"] = options
    return result


def operate(w, k, t, e):
    peer = t.removeprefix("deliver ")
    recipients = [peer] if peer in w.agents else []
    if "scarcity" not in w.atlas or t not in view(w, k, recipients).get("use", {}):
        return "unavailable"
    p = w.agents[k]
    s = site(w, p.location)
    inv = p.inventory
    cargo = w.atlas["scarcity"]["cargo"]
    verb, _, item = t.partition(" ")
    if t == "plant trees":
        inv["water"] -= 1
        s["trees"].append(w.tick + 24)
        e["ready"] = w.tick + 24
        return "accepted"
    if t in ("draw water", "take rain"):
        source = "ground" if verb == "draw" else "water"
        powered = verb == "draw" and s[source] > 4 and s["power"] > 0
        n = min(s[source], 6 if powered else 4)
        s["power"] -= int(powered)
        s[source] -= n
        item = "water"
        inv[item] += n
        e.update(harvest=n, product=item)
    elif verb == "store":
        n = min(3, inv[item], 60 - sum(s["stores"].values()))
        inv[item] -= n
        s["stores"][item] = s["stores"].get(item, 0) + n
    elif verb == "take":
        n = min(3, s["stores"][item])
        s["stores"][item] -= n
        inv[item] += n
    elif verb == "load":
        n = min(8, inv[item])
        inv[item] -= n
        cargo[k] = {"origin": p.location, "item": item, "units": n}
    else:
        load = cargo.pop(k)
        n, item = load["units"], load["item"]
        if verb == "deliver":
            w.agents[peer].inventory[item] += n
            e["recipient"] = peer
        else:
            inv[item] += n
        e["origin_site"] = load["origin"]
        if p.location != load["origin"]:
            count(s, "delivered " + item, n)
    e.update(units=n, resource=item)
    count(s, "handed over " + item if verb == "deliver" else t, n)
    return "accepted"


def environment(w):
    a = w.atlas
    for loc, s in a["scarcity"]["sites"].items():
        built = s["built"]
        sky = a["survival"]["weather"][loc.split("_")[1]]
        if "rain catchment" in built and sky == "storm":
            added = min(2, 36 - s["water"])
            s["water"] += added
            count(s, "rain captured", added)
        if "renewable power" in built and w.tick % 4 == 0:
            s["power"] = min(6, s["power"] + 1)
        while s["trees"] and s["trees"][0] <= w.tick:
            s["trees"].pop(0)
            stock = w.sites[loc].stock
            n = max(0, min(6, a["survival"]["capacity"][loc]["wood"] - stock["wood"]))
            stock["wood"] += n
            count(s, "wood restored", n)
            s["damage"] = max(0, s["damage"] - 15)
        if w.tick % 24 == 0:
            s["ground"] = min(24, s["ground"] + {"heat": 2, "storm": 12}.get(sky, 6))
            # A quiet day lets a site recover. Saturated sites still regenerate slowly.
            delta = min(25, (s["pressure"] - 8) * 2) if s["pressure"] > 8 else -5
            s["damage"] = min(80, max(0, s["damage"] + delta))
            s["pressure"] = 0
        if w.tick % 48 == 0 and "preservation" not in built:
            n = (s["stores"].get("food", 0) + 1) // 2
            if n:
                s["stores"]["food"] -= n
                count(s, "stored food spoiled", n)
    for k, load in list(a["scarcity"]["cargo"].items()):
        if k in a["deaths"]:
            del a["scarcity"]["cargo"][k]
        elif (
            w.tick % 48 == 0
            and load["item"] == "food"
            and "preservation" not in a["artifacts"].get(k, [])
        ):
            load["units"] //= 2
            if not load["units"]:
                del a["scarcity"]["cargo"][k]
