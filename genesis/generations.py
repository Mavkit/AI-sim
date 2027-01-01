"""006D and 006E family, succession and conflict rules. All transfers are local."""

from random import Random

from . import agency, ecology, kinship

DESIGN = "archipelago-generations-v1/006D"
EXTENDED = "archipelago-generations-v3/006E"
AGENCY_STUDIES = {agency.DESIGN, *ecology.STUDIES}
DIALOGUE_STUDIES = {EXTENDED, *AGENCY_STUDIES}
STUDIES = {
    "006D": DESIGN,
    "006E": EXTENDED,
    "006F": agency.DESIGN,
    "006G": ecology.DESIGN,
    "006H": ecology.MIXED,
    "006I": ecology.LEARNING,
    "006J": ecology.SCARCITY,
    "006K": ecology.EXPLICIT,
    "006L": ecology.AID,
    "006M": ecology.CIVIC,
    "006N": ecology.LEGACY,
}
YEAR_HOURS = 4
EXTENDED_HOURS = 200 * YEAR_HOURS
PROMPT = (
    " A biological year lasts four hours. Only adults act. A voluntary family pact "
    "lets either partner choose parent when together. Children depend on parents "
    "for supplies until age 18 and follow on land when neither parent stays. Heirs collect belongings at the site of death. "
    "Disputes can be resolved by yielding or a truce. Contest risks injury or "
    "death for either adult. No family or conflict is required."
)


def initialize(w):
    w.atlas["generations"] = {
        "year_hours": YEAR_HOURS,
        "depth": dict.fromkeys(w.agents, 1),
        "children": {k: [] for k in w.agents},
        "estates": {},
        "conflicts": [],
        "care": {},
    }


def parents(w, k):
    return w.atlas["births"].get(k, {}).get("parents", [])


def eligible(w, key, peer):
    """Exclude direct ancestors and relatives sharing a parent or grandparent."""

    def kin(k):
        return {
            k,
            *parents(w, k),
            *(grand for p in parents(w, k) for grand in parents(w, p)),
        }

    def ancestors(k):
        seen = set()
        stack = list(parents(w, k))
        while stack:
            p = stack.pop()
            if p not in seen:
                seen.add(p)
                stack.extend(parents(w, p))
        return seen

    return (
        not kin(key).intersection(kin(peer))
        and peer not in ancestors(key)
        and key not in ancestors(peer)
    )


def born(w, k):
    a = w.atlas
    g = a["generations"]
    pair = parents(w, k)
    g["depth"][k] = 1 + max(g["depth"][p] for p in pair)
    g["children"][k] = []
    for p in pair:
        g["children"][p].append(k)
    child = w.agents[k]
    child.name = f"{child.name} · G{g['depth'][k]}"
    # The selected parent's model and skill remain those of the descent rule.
    child.values = list(
        dict.fromkeys(w.agents[p].values[0] for p in pair if w.agents[p].values)
    )
    for trait in sorted(child.traits):
        child.traits[trait] = round(sum(w.agents[p].traits[trait] for p in pair) / 2, 2)
    child.background = "Raised by " + " and ".join(pair)
    a["births"][k]["site"] = child.location
    g["care"][k] = {"food": 0, "water": 0}


def care(w, k):
    """Parents can only provision a dependent from stock at the same site."""
    child = w.agents[k]
    if child.age >= 18:
        return
    available = [
        p
        for p in parents(w, k)
        if w.agents[p].location == child.location and p not in w.atlas["deaths"]
    ]
    for item in ("food", "water"):
        if child.inventory[item] or child.needs[item] < 45 or not available:
            continue
        donor = max(available, key=lambda p: w.agents[p].inventory[item])
        if w.agents[donor].inventory[item]:
            w.agents[donor].inventory[item] -= 1
            child.inventory[item] += 1
            w.atlas["generations"]["care"][k][item] += 1
            if w.atlas.get("explicit_resources"):
                kinship.support(w, donor, k)


def view(w, k, peers):
    g = w.atlas["generations"]
    return {
        "generation": g["depth"][k],
        "parents": parents(w, k),
        "children": {
            x: {
                "age": w.agents[x].age,
                "here": w.agents[x].location == w.agents[k].location,
                "alive": x not in w.atlas["deaths"],
            }
            for x in g["children"][k]
        },
        "adults": [x for x in peers if w.agents[x].age >= 18],
        "partners": [
            x
            for x in peers
            if "family" in w.agents[k].pacts.get(x, {}) and eligible(w, k, x)
        ],
        "estates": [
            {
                "from": x,
                "site": e["site"]
                if e["site"] in w.atlas["visited"][k]
                else "unvisited",
                "share": e["shares"][k],
            }
            for x, e in g["estates"].items()
            if k in e["shares"] and k not in e["collected"]
        ],
    }


def bequeath(w, k):
    a = w.atlas
    g = a["generations"]
    p = w.agents[k]
    if k in a["passages"]:
        return
    for group in (
        g["children"][k],
        [x for x, terms in p.pacts.items() if "family" in terms],
        parents(w, k),
    ):
        heirs = sorted(x for x in group if x not in a["deaths"])
        if heirs:
            break
    if not heirs:
        return
    shares = {x: {} for x in heirs}
    for item, n in sorted(p.inventory.items()):
        q, r = divmod(n, len(heirs))
        for i, x in enumerate(heirs):
            shares[x][item] = q + int(i < r)
        p.inventory[item] = 0
    g["estates"][k] = {
        "hour": w.tick,
        "site": p.location,
        "shares": shares,
        "collected": {},
    }
    for x in heirs:
        collect(w, x)


def collect(w, key):
    p = w.agents[key]
    for estate in w.atlas["generations"]["estates"].values():
        if (
            key not in estate["shares"]
            or key in estate["collected"]
            or p.location != estate["site"]
        ):
            continue
        for item, n in estate["shares"][key].items():
            p.inventory[item] += n
        estate["collected"][key] = w.tick


def contest(w, pair, winner, e):
    """One recorded risk for the losing adult in a settled contest."""
    loser = next(x for x in pair if x != winner)
    a = w.atlas
    rng = Random(f"conflict:{a['seed']}:{w.tick}:{pair}")
    v = a["survival"]["people"][loser]
    loss = min(v["health"], 100 if rng.random() < 0.15 else 30)
    v["health"] -= loss
    result = {
        "hour": w.tick,
        "site": w.agents[loser].location,
        "winner": winner,
        "loser": loser,
        "injury": loss,
        "fatal": v["health"] == 0,
    }
    e["conflict"] = result
    a["generations"]["conflicts"].append(result)
