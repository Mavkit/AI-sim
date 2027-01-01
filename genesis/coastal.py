"""006K. Local observations only. No destination, recipe or assigned objective."""

from random import Random


def initialize(w):
    d = w.atlas["ecology"]
    for g, home in w.atlas["homes"].items():
        cap = d["sites"][home]["capacity"]["fish"]
        d["regions"][g]["coast"] = {
            "stock": 2 * cap,
            "capacity": 2 * cap,
            "shore_before": cap,
            "notes": [],
            "trips": 0,
            "caught": 0,
            "injuries": 0,
        }


def coast(w, loc):
    d = w.atlas["ecology"]
    return d["regions"][d["zones"][loc]]["coast"]


def trace(w, loc, p):
    # Record physical activity only, never another resident's words or identity.
    if p.action == "make" and p.target in {
        "charcoal",
        "brick",
        "glass",
        "dry provisions",
    }:
        coast(w, loc)["fire"] = w.tick
    if loc.startswith("beach_") and p.action in {
        "mark_wood",
        "attach_mark",
        "record_event",
    }:
        marks = coast(w, loc).setdefault("marks", [])
        if w.tick not in marks:
            marks.append(w.tick)


def environment(w):
    a = w.atlas
    coasts = a["coasts"]
    for i, loc in enumerate(coasts):
        c = coast(w, loc)
        if "marks" in c:
            c["marks"] = [t for t in c["marks"] if w.tick - t < 36]
        shore = a["ecology"]["sites"][loc]["stock"]["fish"]
        if w.tick % 24 == 0:
            if c["stock"] and a["ecology"]["season"] != "winter":
                c["stock"] = min(c["capacity"], c["stock"] + max(1, c["stock"] // 5))
            c["shore_before"] = shore
        sky = a["survival"]["weather"][loc.split("_")[1]]
        notes = c["notes"] = []
        rng = Random(f"surf:{a['seed']}:{loc}:{(w.tick - 1) // 24}")
        step = rng.choice([-1, 1])
        direction = "east" if step == 1 else "west"
        if rng.random() < 0.25:
            notes.append("A piece of unfamiliar wood lies in the tide line.")
        if sky != "storm" and (w.tick - 1) % 24 in range(16, 20):
            notes.append(
                f"At dusk birds fly {direction} until they vanish over the water."
            )
        if sky == "fair" and rng.random() < 0.12:
            notes.append(
                f"A faint mountain outline appears on the {direction} horizon."
            )
        for side, offset in (("east", 1), ("west", -1)):
            other = coast(w, coasts[(i + offset) % len(coasts)])
            if sky == "fair" and "fire" in other and 0 < w.tick - other["fire"] <= 6:
                notes.append(f"A thin plume of smoke rises on the {side} horizon.")
            if any(24 <= w.tick - t < 36 for t in other.get("marks", [])):
                notes.append("A floating wood chip bears unfamiliar cut marks.")
        c["notes"] = list(dict.fromkeys(notes))


def observe(w, k, result):
    loc = w.agents[k].location
    c = coast(w, loc)
    notes = list(c["notes"])
    shore = result["local"]["fish"]
    if shore < c["shore_before"]:
        notes.append("Fish in the shallows have thinned since the last tide.")
    if c["stock"]:
        if c["stock"] >= 4:
            notes.append(
                "A large school of fish breaks the surface beyond reach of shore."
            )
        else:
            notes.append("A few fish surface far beyond the shallows.")
        if "water transport" in w.atlas["artifacts"].get(k, []):
            notes.append(
                "An offshore round trip can yield 3–5 fish. Rough water risks injury and an empty catch, especially in storms."
            )
            result["offshore"] = True
    if notes:
        result["coast"] = notes


def fish(w, k, e, bonus):
    loc = w.agents[k].location
    c = coast(w, loc)
    c["trips"] += 1
    storm = w.atlas["survival"]["weather"][loc.split("_")[1]] == "storm"
    risk = 0.40 if storm else 0.10
    if "navigation" in w.atlas["artifacts"][k]:
        risk /= 2
    if Random(f"waves:{w.atlas['seed']}:{k}:{w.tick}").random() < risk:
        person = w.atlas["survival"]["people"][k]
        hurt = max(0, min(6, person["health"] - 1))
        person["health"] -= hurt
        c["injuries"] += int(hurt > 0)
        e.update(injury=hurt, harvest=0, taken=0)
        return "rough_seas"
    n = min(c["stock"], 3 + min(2, bonus))
    c["stock"] -= n
    c["caught"] += n
    w.agents[k].inventory["food"] += n
    e.update(harvest=n, product="food", taken=n)
    return "accepted"
