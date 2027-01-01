"""006K personal relationships. Only resolved interactions change these ties."""

PROMPT = (
    " Your private preferences (0–100) can change in importance. Others decide for themselves."
    " Friendship, independence, teaching and raising children are optional paths."
    " A family invitation is a proposal. Agreeing permits either adult to choose parent"
    " while together. Agreement alone creates no child. Either may refuse or leave."
    " Nearby parents supply dependent children from their own food and water until age 18."
    " Children can learn by watching. Knowledge and possessions can outlast you."
)


def introduce(w, k):
    a = w.atlas
    g = a["generations"]
    m = a["agency"][k]["motives"]
    # Use the original matched founder traits. No extra draws from the world RNG.
    g.setdefault("relationships", {})[k] = {
        "preferences": {
            "companionship": round((m["belonging"] + m["attachment"]) / 2),
            "children": m["family"],
            "independence": m["autonomy"],
            "legacy": round((m["purpose"] + m["security"]) / 2),
            "caregiving": round((2 * m["attachment"] + m["family"]) / 3),
        },
        "ties": {},
        "care_given": 0,
        "care_joy": 0,
    }
    for parent in a["births"].get(k, {}).get("parents", []):
        bond(w, parent, k, 40)


def bond(w, first, second, change):
    profiles = w.atlas["generations"]["relationships"]
    for k, other in ((first, second), (second, first)):
        profile = profiles[k]
        ties = profile["ties"]
        scale = (
            (0.5 + profile["preferences"]["companionship"] / 100) if change > 0 else 1
        )
        ties[other] = max(0, min(100, ties.get(other, 0) + round(scale * change)))


def support(w, donor, child):
    profile = w.atlas["generations"]["relationships"][donor]
    profile["care_given"] += 1
    profile["last_care"] = {"hour": w.tick, "child": child}
    bond(w, donor, child, 4)


def interact(w, event, other):
    k = event["actor"]
    p = event["proposal"]
    verb = p["action"]
    if verb == "say":
        # A monologue cannot earn attachment. Count replies to prior speech.
        previous = w.atlas["community"][k]["inbox"].get(other)
        if previous and previous["hour"] < w.tick and not previous.get("answered"):
            previous["answered"] = True
            bond(w, k, other, 2)
    elif verb in {"give", "assist", "teach", "accept", "parent"}:
        if (
            verb == "give"
            and p.get("resource") in {"food", "water"}
            and other in w.atlas["generations"]["children"][k]
            and w.agents[other].age < 18
            and w.agents[other].needs[p["resource"]] >= 45
            and w.agents[other].inventory[p["resource"]] == 1
        ):
            support(w, k, other)
        else:
            bond(w, k, other, 5)
    elif verb == "agree":
        bond(w, k, other, 8)
    elif verb in {"dispute", "contest", "leave_pact"}:
        bond(w, k, other, -20)


def finish(w, k):
    """Joy follows provision of needed supplies, never a promise or birth alone."""
    s = w.atlas["generations"]["relationships"][k]
    elapsed = w.tick - s.get("last_care", {}).get("hour", -24)
    s["care_joy"] = round(
        6 * s["preferences"]["caregiving"] / 100 * max(0, 24 - elapsed) / 24
    )
    return s["care_joy"]


def view(w, k, ctx):
    a = w.atlas
    g = a["generations"]
    profile = g["relationships"][k]
    pref = profile["preferences"]
    person = w.agents[k]
    family = ctx["family"]
    living = [x for x, v in family["children"].items() if v["alive"]]
    dependents = [x for x in living if w.agents[x].age < 18]
    urgency = ctx["personal"]["immediate"]["urgent"]
    age_fraction = min(1, person.age / a["rules"]["lifespan"])
    life = a["community"][k]
    ties = profile["ties"]
    local = {}
    worry = 0
    for other in ctx["peers"]:
        strength = ties.get(other, 0)
        partner = "family" in person.pacts.get(other, {})
        if not (strength or partner or other in dependents):
            continue
        peer = w.agents[other]
        health = a["survival"]["people"][other]["health"]
        info = {"attachment": strength}
        if other in dependents:
            info["dependent"] = True
            info["needs_supplies"] = [
                item
                for item in ("food", "water")
                if not peer.inventory[item] and peer.needs[item] >= 35
            ]
        if (
            other in ctx["personal"]["visible_distress"]
            or health < 75
            or info.get("needs_supplies")
        ):
            info["at_risk"] = True
            worry = max(
                worry, strength, pref["caregiving"] if other in dependents else 0
            )
        local[other] = info
    close = sorted(
        local,
        key=lambda x: (
            not local[x].get("at_risk"),
            x not in dependents,
            -local[x]["attachment"],
            x,
        ),
    )[:4]
    desired = round(
        pref["children"] * max(0, 1 - 0.25 * len(living)) * (0.35 if urgency else 1)
    )
    impulses = ctx["personal"]["motivation_now"]
    impulses.update(
        family=desired,
        companionship=round(pref["companionship"] * (0.5 + life["loneliness"] / 200)),
        legacy=round(pref["legacy"] * (0.35 + 0.65 * age_fraction)),
        protect_dependents=max(worry, pref["caregiving"] if dependents else 0)
        if dependents
        else 0,
        fear_of_loss=worry,
    )
    family["preferences"] = dict(pref)
    family["nearby_ties"] = {x: local[x] for x in close}
    family["care_joy"] = profile["care_joy"]
    family["aging"] = {
        "age": person.age,
        "lifespan": a["rules"]["lifespan"],
        "hours_per_year": g["year_hours"],
    }
    if profile.get("last_care"):
        family["last_care"] = dict(profile["last_care"])
    if "reply_to" in ctx:
        return
    pending = {
        x: v["terms"]
        for x, v in ctx["pacts"]["invitations"].items()
        if v["pact"] == "family"
    }
    if pending:
        family["family_invitations"] = pending
    if not a["rules"]["growth"]:
        return
    # Menu availability mirrors the existing spacing and capacity checks.
    if family["partners"]:

        def ready(x):
            return all(
                w.tick - a["births"][child]["hour"] >= g["year_hours"]
                for child in g["children"][x]
            )

        family["partners"] = [
            x
            for x in family["partners"]
            if ready(x)
            and ready(k)
            and len(w.agents) - len(a["deaths"]) < a["rules"]["limit"]
        ]
    if pending or family["partners"] or desired >= 60:
        family["options"] = (
            "If desired, invite an adult with pact family and your own terms in title. Use agree or refuse on a received invitation. Only parent with a listed partner starts parenthood."
        )
