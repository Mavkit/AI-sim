"""006L: local evidence, voluntary help and the consequences of losing neighbours."""

from typing import Literal, get_args

from . import kinship

Intent = Literal["ask_water", "ask_food", "promise_water", "promise_food"]
INTENTS = get_args(Intent)
PROMPT = (
    " Nearby signs are observations, not exact needs. Speech intents ask_water, ask_food,"
    " promise_water or promise_food address each listener. A promise is for one unit within"
    " 24 hours. Only giving or delivering it counts. Returning help is optional."
    " People can remember help and missed promises. Lost workers cannot gather or teach."
    " You decide whom to help, if anyone."
)


def state(w, k):
    return w.atlas["aid"]["people"].setdefault(
        k,
        {
            "memory": [],
            "gratitude": {},
            "guilt": 0,
            "concern": 0,
        },
    )


def remember(w, k, other, result, item):
    s = state(w, k)
    note = {"hour": w.tick, "who": other, "result": result, "item": item}
    s["memory"] = (s["memory"] + [note])[-12:]


def count(w, site, what, n=1):
    stats = w.atlas["aid"]["counts"].setdefault(site, {})
    stats[what] = stats.get(what, 0) + n


def observe(w, k, ctx):
    """No island census, private inventories or observations from another site."""
    a = w.atlas
    s = state(w, k)
    ties = a["generations"]["relationships"][k]["ties"]
    signs = ctx["personal"].get("symptoms_nearby", {})
    peers = ctx["peers"]
    traits = w.agents[k].traits
    concern = max(
        (
            min(
                100,
                round(
                    40 * traits["empathy"]
                    + 20 * traits["cooperativeness"]
                    + ties.get(x, 0) * 0.4
                    + 10 * (len(items) - 1)
                ),
            )
            for x, items in signs.items()
        ),
        default=0,
    )
    s["concern"] = concern
    owed = {x: s["gratitude"][x] for x in peers if s["gratitude"].get(x)}
    commitments = [
        dict(d) for d in a["aid"]["open"] if k in (d["donor"], d["recipient"])
    ]
    view = {
        "neighbours_seen": len(peers),
        "showing_distress": len(signs),
        "recent": s["memory"][-4:],
        "requests_and_promises": commitments[-4:],
        "gratitude_nearby": owed,
        "guilt": s["guilt"],
    }
    if signs:
        view["common_signs"] = {
            label: sum(label in items for items in signs.values())
            for label in sorted({x for items in signs.values() for x in items})
        }
    ctx["mutual_aid"] = view
    motives = ctx["personal"]["motivation_now"]
    motives["concern"] = concern
    motives["reciprocate"] = round(
        max(owed.values(), default=0) * (0.5 + 0.5 * traits["cooperativeness"])
    )
    if commitments or any(x in owed for x in signs):
        w.agents[k].routine = None


def record(w, e):
    if e["outcome"] != "accepted":
        return
    a = w.atlas["aid"]
    k = e["actor"]
    q = e["proposal"]
    verb = q["action"]
    target = q.get("target")
    site = e["location"]
    intent = e.get("intent")
    if verb == "say" and intent in INTENTS:
        kind, item = intent.split("_")
        donor, recipient = (k, target) if kind == "promise" else (target, k)
        for d in a["open"]:
            if (d["donor"], d["recipient"], d["item"]) == (donor, recipient, item):
                if d["kind"] == "promise" or kind == "ask":
                    return
                a["open"].remove(d)
                break
        a["open"].append(
            {
                "kind": kind,
                "donor": donor,
                "recipient": recipient,
                "item": item,
                "hour": w.tick,
                "due": w.tick + 24,
                "site": site,
            }
        )
        count(w, site, kind)
        return
    if (
        verb == "use"
        and target
        and target != "take rain"
        and target.startswith(("store ", "take "))
    ):
        count(w, site, target.split()[0], e["units"])
    if verb in ("deposit", "withdraw"):
        count(w, site, "store" if verb == "deposit" else "take")
    if verb == "give":
        item = q["resource"]
        n = 1
    elif verb == "use" and e.get("recipient"):
        target = e["recipient"]
        item = e["resource"]
        n = e["units"]
    else:
        return
    if item not in ("food", "water"):
        return
    count(w, site, item, n)
    thanks = state(w, target)["gratitude"]
    thanks[k] = min(
        100,
        thanks.get(k, 0) + round(20 + 25 * w.agents[target].traits["agreeableness"]),
    )
    previous = state(w, k)["gratitude"]
    if previous.get(target):
        count(w, site, "returned")
        previous.pop(target)
    remember(w, k, target, "gave", item)
    remember(w, target, k, "received", item)
    for d in a["open"][:]:
        if (d["donor"], d["recipient"], d["item"]) == (k, target, item):
            a["open"].remove(d)
            if d["kind"] == "promise":
                count(w, site, "kept")
                remember(w, target, k, "kept promise", item)
                kinship.bond(w, k, target, 5)


def close(w):
    """Resolve after all work. A departure is observable, not evidence of intent."""
    a = w.atlas["aid"]
    for d in a["open"][:]:
        k, other, item = d["donor"], d["recipient"], d["item"]
        if k in w.atlas["deaths"] or other in w.atlas["deaths"]:
            a["open"].remove(d)
            continue
        donor, recipient = w.agents[k], w.agents[other]
        if d["kind"] == "ask":
            if (
                donor.location != d["site"]
                and recipient.location == d["site"]
                and w.tick > d["hour"]
            ):
                remember(w, other, k, "left after request", item)
                remember(w, k, other, "left after request from", item)
                count(w, d["site"], "left")
                a["open"].remove(d)
            elif recipient.location != d["site"] or w.tick >= d["due"]:
                a["open"].remove(d)
            continue
        if w.tick >= d["due"]:
            remember(w, other, k, "missed promise", item)
            remember(w, k, other, "failed to deliver", item)
            count(w, d["site"], "missed")
            s = state(w, k)
            tie = w.atlas["generations"]["relationships"][k]["ties"].get(other, 0)
            s["guilt"] = min(
                100, s["guilt"] + round(10 + 30 * donor.traits["empathy"] + tie * 0.25)
            )
            kinship.bond(w, k, other, -8)
            a["open"].remove(d)


def loss(w, k):
    """Retire private skills. Taught copies, built works and writings survive."""
    a = w.atlas
    methods = a["methods"].pop(k, [])
    practice = a["learning"].get(k, {}).pop("practice", {})
    last = [
        m
        for m in methods
        if not any(
            m in known for key, known in a["methods"].items() if key not in a["deaths"]
        )
    ]
    a["aid"]["losses"][k] = {
        "site": w.agents[k].location,
        "skill": w.agents[k].skill,
        "practice": practice,
        "last_methods": last,
    }
    for project in a["projects"].values():
        if project["owner"] == k and project["stage"] in ("proposed", "validated"):
            project["stage"] = "abandoned"


def bereaved(w, k, other):
    s = state(w, k)
    s["gratitude"].pop(other, None)
    remember(w, k, other, "lost neighbour", w.agents[other].skill)
    if any(
        n["who"] == other
        and n["result"] in ("failed to deliver", "left after request from")
        for n in s["memory"]
    ):
        s["guilt"] = min(100, s["guilt"] + round(30 * w.agents[k].traits["empathy"]))


def mood(w, k):
    s = state(w, k)
    s["guilt"] = max(0, s["guilt"] - 1)
    if w.tick % 24 == 0:
        s["gratitude"] = {x: n - 1 for x, n in s["gratitude"].items() if n > 1}
    grief = w.atlas["agency"][k]["grief"]
    return round((max(s["gratitude"].values(), default=0) - grief - s["guilt"]) / 12)
