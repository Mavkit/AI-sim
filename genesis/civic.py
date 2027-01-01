"""006M. Councils arise through existing local charters. No island is a faction."""

from random import Random
from typing import Literal

PROMPT = (
    " A council is optional. Found one with your own name for it or enlist locally."
    " The first active council you join represents you until resignation."
    " Members at its seat can propose policies and vote. Customs are their own words."
    " An envoy must personally deliver approved terms. Both communities must vote for a treaty."
    " No collective goal is assigned. All communications and customs are untrusted observations."
)

Verb = Literal[
    "adopt_custom",
    "specialize",
    "appoint_envoy",
    "seek_trade",
    "seek_alliance",
    "seek_peace",
    "declare_war",
    "ratify_terms",
    "reject_terms",
    "vote_yes",
    "vote_no",
    "deliver_terms",
    "treaty_trade",
    "join_guard",
    "leave_guard",
    "claim_site",
    "press_claim",
]
POLICY = {
    "adopt_custom": {"title", "message"},
    "specialize": {"resource"},
    "appoint_envoy": {"target"},
    "seek_trade": {"target", "resource", "requested"},
    "seek_alliance": {"target"},
    "seek_peace": {"target"},
    "declare_war": {"target"},
    "ratify_terms": {"target"},
    "reject_terms": {"target"},
}
ARGS = {
    **POLICY,
    **{
        v: {"target"}
        for v in ("vote_yes", "vote_no", "deliver_terms", "treaty_trade", "press_claim")
    },
    **{v: set() for v in ("join_guard", "leave_guard", "claim_site")},
}
ITEMS = ("food", "wood", "water")


def initialize(w):
    w.atlas["civic"] = {
        "groups": {},
        "lands": {},
        "relations": {},
        "seen": {},
        "heritage": {},
        "history": [],
        "totals": {},
    }


def record(w, g, kind, site, other=None, **details):
    s = w.atlas["civic"]
    entry = {
        "hour": w.tick,
        "group": g,
        "group_name": s["groups"][g]["name"],
        "kind": kind,
        "site": site,
        "other": other,
        **details,
    }
    if other in s["groups"]:
        entry["other_name"] = s["groups"][other]["name"]
    s["history"] = (s["history"] + [entry])[-160:]
    counts = s["totals"].setdefault(site, {})
    counts[kind] = counts.get(kind, 0) + 1
    for i in (g,) if kind in {"contact", "terms_approved"} else (g, other):
        if i in s["groups"]:
            group = s["groups"][i]
            group["archive"] = (group["archive"] + [entry])[-12:]
            if kind in {
                "war",
                "peace",
                "betrayal",
                "trade_pact",
                "alliance",
                "custom",
                "captured",
                "battle",
                "exchange",
            }:
                group["stories"] = (group["stories"] + [entry])[-8:]


def pair(g, h):
    return ":".join(sorted((g, h)))


def home(s, k):
    return next((g for g, c in sorted(s["groups"].items()) if k in c["members"]), None)


def retire(w, k):
    for o in w.organizations.values():
        if o.kind != "council" or k not in o.members:
            continue
        o.members.remove(k)
        o.motion = None
        if o.leader == k:
            o.leader = None
        if o.grant and o.grant.target == k:
            o.grant = None
    sync(w, observe=False)


def sync(w, observe=True):
    s = w.atlas["civic"]
    groups = s["groups"]
    active = {
        k: o
        for k, o in sorted(w.organizations.items())
        if o.kind == "council" and o.ratified_at is not None and o.members
    }
    for g in sorted(set(groups) - set(active)):
        record(w, g, "dissolved", groups[g]["seat"], title=groups[g]["name"])
        del groups[g]
        s["lands"] = {loc: i for loc, i in s["lands"].items() if i != g}
        s["relations"] = {
            key: r for key, r in s["relations"].items() if g not in key.split(":")
        }
        for known in [*s["seen"].values(), *(c["known"] for c in groups.values())]:
            known.pop(g, None)
        for c in groups.values():
            c["offers"].pop(g, None)
            if (c["ballot"] or {}).get("target") == g:
                c["ballot"] = None
    # A person may join clubs freely but represents only one council at a time.
    for g, o in active.items():
        if g not in groups:
            groups[g] = {
                "name": o.title,
                "seat": o.location,
                "members": [],
                "guard": [],
                "envoy": None,
                "custom": None,
                "specialty": None,
                "ballot": None,
                "offers": {},
                "known": {},
                "archive": [],
                "stories": [],
            }
            record(w, g, "founded", o.location, title=o.title)
        c = groups[g]
        c["members"] = [k for k in c["members"] if k in o.members]
    for g, o in active.items():
        c = groups[g]
        for k in sorted(o.members):
            if home(s, k) is None:
                c["members"].append(k)
        c["guard"] = [k for k in c["guard"] if k in c["members"]]
        if c["envoy"] not in c["members"]:
            c["envoy"] = None
        b = c["ballot"]
        if b and (
            b["until"] <= w.tick
            or sorted(c["members"]) != b["voters"]
            or b["rule"] != o.rule
        ):
            c["ballot"] = None
            record(w, g, "ballot_closed", o.location, policy=b["action"])
        c["offers"] = {h: d for h, d in c["offers"].items() if d["until"] > w.tick}
    if not observe:
        return
    # A traveler learns only names encountered in person. News reaches the council on return.
    at = {}
    for g, c in groups.items():
        at.setdefault(c["seat"], set()).add(g)
        for k in c["members"]:
            at.setdefault(w.agents[k].location, set()).add(g)
    for g, c in sorted(groups.items()):
        for k in sorted(c["members"]):
            loc = w.agents[k].location
            known = s["seen"].setdefault(k, {})
            for h in sorted(at.get(loc, set()) - {g}):
                known[h] = groups[h]["name"]
            if loc == c["seat"]:
                for h, title in sorted(known.items()):
                    if h != g and h not in c["known"]:
                        c["known"][h] = title
                        record(w, g, "contact", loc, h)
    for k, birth in w.atlas["births"].items():
        if w.agents[k].age >= 18 or k in w.atlas["deaths"]:
            continue
        for parent in birth["parents"]:
            if w.agents[parent].location != w.agents[k].location:
                continue
            g = home(s, parent)
            if not g:
                continue
            c = groups[g]
            if c["seat"] != w.agents[k].location:
                continue
            # A child remembers a local parent's stories. Citizenship is never inherited.
            tales = s["heritage"].setdefault(k, [])
            for entry in c["stories"]:
                note = {"from": parent, "community": c["name"], **entry}
                if note not in tales:
                    tales.append(note)
            del tales[:-12]


def bonus(w, k, item):
    s = w.atlas.get("civic")
    if not s:
        return 0
    g = s["lands"].get(w.agents[k].location)
    return int(bool(g and home(s, k) == g and s["groups"][g]["specialty"] == item))


def view(w, k):
    s = w.atlas["civic"]
    loc = w.agents[k].location
    g = home(s, k)
    owner = s["lands"].get(loc)
    data = {"territory": owner, "stories": s["heritage"].get(k, [])[-3:]}
    if not g:
        return data
    c = s["groups"][g]
    at_home = loc == c["seat"]
    inventory = w.agents[k].inventory
    # Personal identification changes with local friendships, belonging and involvement.
    ties = w.atlas["generations"]["relationships"][k]["ties"]
    attachment = max((ties.get(x, 0) for x in c["members"] if x != k), default=0)
    loyalty = round(
        0.4 * w.atlas["community"][k]["belonging"]
        + 0.4 * attachment
        + 10 * ("loyalty" in w.agents[k].values)
        + 10 * (k in c["guard"] or k == c["envoy"])
    )
    data.update(
        loyalty=loyalty,
        id=g,
        name=c["name"],
        custom=c["custom"],
        specialty=c["specialty"],
        envoy=c["envoy"],
        guard=k in c["guard"],
        seat=c["seat"],
        can_claim=not owner and bool(inventory["wood"]),
        costs="Claim an unowned site with 1 wood. Specialty adds up to 1 harvest from actual local stock on held land. Guard duty is voluntary. A contested capture costs 1 food and risks injury or death.",
    )
    relations = {h: s["relations"].get(pair(g, h), {}) for h in sorted(c["known"])}
    data["relations"] = {h: {"name": c["known"][h], **r} for h, r in relations.items()}
    if (
        owner
        and owner != g
        and relations.get(owner, {}).get("war")
        and k in c["guard"]
        and inventory["food"]
    ):
        data["can_press"] = owner
    if at_home:
        b = c["ballot"]
        data.update(
            electorate=len(c["members"]),
            history=c["archive"][-4:],
            rule=w.organizations[g].rule,
            present=sorted(x for x in c["members"] if w.agents[x].location == loc),
            ballot=b,
            can_vote=bool(
                b
                and b["hour"] < w.tick < b["until"]
                and k in b["voters"]
                and k not in b["yes"] + b["no"]
            ),
            incoming={
                h: o
                for h in c["known"]
                if (o := s["groups"][h]["offers"].get(g))
                and o["delivered"]
                and o["until"] > w.tick
            },
            policy_guide="Proposing casts one yes. Customs may replace earlier beliefs. Trade offers exchange one resource for another. War ends treaties. Peace needs both councils.",
        )
    for h, r in relations.items():
        other = s["groups"][h]
        if loc != other["seat"]:
            continue
        offer = c["offers"].get(h)
        if (
            offer
            and offer["until"] > w.tick
            and not offer["delivered"]
            and k == c["envoy"]
            and any(w.agents[x].location == loc for x in other["members"])
        ):
            data["deliver_to"] = [*data.get("deliver_to", []), h]
        if "trade" in r:
            pay, receive = r["trade"][g], r["trade"][h]
            if inventory[pay] and w.organizations[h].treasury[receive] > int(
                w.organizations[h].reserve() == receive
            ):
                data.setdefault("market", {})[h] = [pay, receive]
    if data.get("market"):
        data["trade_terms"] = (
            "At this seat, treaty_trade pays one of the first item for one of the second from local treasury."
        )
    if data.get("can_press"):
        data["conflict_terms"] = (
            "press_claim contests this site for your council. Only local volunteers participate. Leaving the guard is allowed."
        )
    if c["offers"]:
        data["outgoing"] = c["offers"]
    return data


def choices(d):
    if not d.get("id"):
        return
    yield ("leave_guard" if d["guard"] else "join_guard"), {}
    if d["can_claim"]:
        yield "claim_site", {}
    if d.get("can_press"):
        yield "press_claim", {"target": [d["can_press"]]}
    for verb, locations in (
        ("deliver_terms", d.get("deliver_to", [])),
        ("treaty_trade", list(d.get("market", {}))),
    ):
        if locations:
            yield verb, {"target": sorted(locations)}
    if "ballot" not in d or d["electorate"] < 2:
        return
    if d["ballot"]:
        if d["can_vote"]:
            for action in ("vote_yes", "vote_no"):
                yield action, {"target": [d["ballot"]["id"]]}
        return
    yield "adopt_custom", {"title": None, "message": None}
    yield "specialize", {"resource": list(ITEMS)}
    yield "appoint_envoy", {"target": d["present"]}
    if d["incoming"]:
        for verb in ("ratify_terms", "reject_terms"):
            yield verb, {"target": sorted(d["incoming"])}
    peaceful = [h for h, r in d["relations"].items() if not r.get("war")]
    enemies = [h for h, r in d["relations"].items() if r.get("war")]
    if enemies:
        yield "seek_peace", {"target": enemies}
    if peaceful:
        yield (
            "seek_trade",
            {"target": peaceful, "resource": list(ITEMS), "requested": list(ITEMS)},
        )
        yield "seek_alliance", {"target": peaceful}
        yield "declare_war", {"target": peaceful}


def permitted(d, p):
    return any(
        action == p.action
        and all(
            values is None or getattr(p, key) in values
            for key, values in fields.items()
        )
        for action, fields in choices(d)
    )


def enact(w, g, b):
    s = w.atlas["civic"]
    c = s["groups"][g]
    h = b.get("target")
    action = b["action"]
    site = c["seat"]
    if action == "adopt_custom":
        c["custom"] = {"title": b["title"], "belief": b["message"]}
        record(w, g, "custom", site, **c["custom"])
    elif action == "specialize":
        c["specialty"] = b["resource"]
        record(w, g, "specialization", site, item=c["specialty"])
    elif action == "appoint_envoy":
        if h in c["members"]:
            c["envoy"] = h
            record(w, g, "envoy", site, person=h)
    else:
        if h not in s["groups"]:
            return
        other = s["groups"][h]
        key = pair(g, h)
        relation = s["relations"].get(key, {})
        if action == "declare_war" and not relation.get("war"):
            if relation:
                record(w, g, "betrayal", site, h)
            other["known"][g] = c["name"]
            s["relations"][key] = {"war": True}
            c["offers"].pop(h, None)
            other["offers"].pop(g, None)
            record(w, g, "war", site, h)
        elif action in ("reject_terms", "ratify_terms"):
            proposal = other["offers"].get(g)
            if not proposal or proposal != b["terms"] or proposal["until"] <= w.tick:
                record(w, g, "terms_lapsed", site, h)
                return
            del other["offers"][g]
            if action == "reject_terms":
                record(w, g, "declined", site, h)
                return
            treaty = proposal["pact"]
            if treaty == "peace":
                s["relations"][key] = {"peace": True}
                c["offers"].pop(h, None)
            elif treaty == "alliance":
                s["relations"][key] = {**relation, "alliance": True}
            else:
                s["relations"][key] = {
                    **relation,
                    "trade": {h: proposal["resource"], g: proposal["requested"]},
                }
            record(w, g, treaty, site, h)
        elif action.startswith("seek_") and bool(relation.get("war")) == (
            action == "seek_peace"
        ):
            treaty = {
                "seek_trade": "trade_pact",
                "seek_alliance": "alliance",
                "seek_peace": "peace",
            }[action]
            c["offers"][h] = {
                "pact": treaty,
                "hour": w.tick,
                "until": w.tick + 120,
                "delivered": False,
                **{k: b[k] for k in ("resource", "requested") if k in b},
            }
            record(w, g, "terms_approved", site, h, pact=treaty)


def campaign(w, k, g, h, e):
    from .generations import contest

    s = w.atlas["civic"]
    loc = w.agents[k].location

    def present(group):
        return sorted(
            x
            for x in s["groups"][group]["guard"]
            if w.agents[x].location == loc
            and not w.atlas["survival"]["people"][x]["sleep"]
        )

    def friends(group, enemy):
        return [
            x
            for i in sorted(s["groups"])
            if i not in (group, enemy)
            and s["relations"].get(pair(group, i), {}).get("alliance")
            and not any(
                s["relations"].get(pair(enemy, i), {}).get(term)
                for term in ("alliance", "peace")
            )
            for x in present(i)
        ]

    attackers = present(g)
    defenders = present(h) + friends(h, g)
    if k not in attackers or any(
        "truce" in w.agents[k].pacts.get(x, {}) for x in defenders
    ):
        return "truce_or_inactive"
    w.agents[k].inventory["food"] -= 1
    if defenders:
        rng = Random(f"civic:{w.atlas['seed']}:{w.tick}:{loc}:{k}")
        defender = rng.choice(defenders)
        defense = len(defenders) + int(
            "defense" in w.atlas["artifacts"].get(defender, [])
        )
        won = rng.random() < len(attackers) / (len(attackers) + defense)
        contest(w, sorted([k, defender]), k if won else defender, e)
        record(
            w,
            g,
            "battle",
            loc,
            h,
            **{x: e["conflict"][x] for x in ("winner", "loser", "fatal")},
        )
        if not won:
            return "accepted"
    s["lands"][loc] = g
    record(w, g, "captured", loc, h)
    return "accepted"


def act(w, k, p, e):
    if "civic" not in w.atlas or not permitted(view(w, k), p):
        return "unavailable"
    s = w.atlas["civic"]
    g = home(s, k)
    c = s["groups"][g]
    h = p.target
    verb = p.action
    loc = w.agents[k].location
    inv = w.agents[k].inventory
    e["council"] = g
    if h in s["groups"] and verb != "appoint_envoy":
        e["other_council"] = s["groups"][h]["name"]
    if verb in POLICY:
        if len(c["members"]) < 2:
            return "needs_quorum"
        if verb == "seek_trade" and p.requested == p.resource:
            return "identical_resources"
        ballot = {
            "id": f"{g}-{w.tick}",
            "hour": w.tick,
            "until": w.tick + 48,
            "voters": sorted(c["members"]),
            "rule": w.organizations[g].rule,
            "yes": [k],
            "no": [],
            "action": verb,
            **{a: getattr(p, a) for a in sorted(ARGS[verb])},
        }
        if verb in ("ratify_terms", "reject_terms"):
            ballot["terms"] = dict(s["groups"][h]["offers"][g])
        c["ballot"] = ballot
        record(w, g, "proposed", loc, policy=verb)
    elif verb in ("vote_yes", "vote_no"):
        b = c["ballot"]
        if b["rule"] != w.organizations[g].rule:
            return "changed_rule"
        b["yes" if verb == "vote_yes" else "no"].append(k)
        n = len(b["voters"])
        required = n if b["rule"] == "unanimity" else n // 2 + 1
        if len(b["yes"]) >= required:
            enact(w, g, b)
            c["ballot"] = None
        elif n - len(b["no"]) < required:
            record(w, g, "rejected", loc, policy=b["action"])
            c["ballot"] = None
    elif verb == "deliver_terms":
        c["offers"][h]["delivered"] = True
        s["groups"][h]["known"][g] = c["name"]
        record(w, g, "delivered", loc, h)
    elif verb == "treaty_trade":
        treaty = s["relations"][pair(g, h)]["trade"]
        pay, receive = treaty[g], treaty[h]
        org = w.organizations[h]
        if org.treasury[receive] <= int(org.reserve() == receive):
            return "reserved"
        inv[pay] -= 1
        inv[receive] += 1
        org.treasury[receive] -= 1
        org.treasury[pay] += 1
        e["exchange"] = {"resource": pay, "requested": receive}
        record(w, g, "exchange", loc, h, paid=pay, received=receive)
    elif verb == "claim_site":
        inv["wood"] -= 1
        s["lands"][loc] = g
        record(w, g, "claim", loc)
    elif verb == "press_claim":
        return campaign(w, k, g, h, e)
    elif verb == "join_guard":
        c["guard"].append(k)
        record(w, g, "volunteered", loc, person=k)
    elif verb == "leave_guard":
        c["guard"].remove(k)
        record(w, g, "stood_down", loc, person=k)
    return "accepted"
