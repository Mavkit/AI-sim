"""006N. Local demographic memory, private motives and voluntary invitations."""

from typing import Literal, get_args

from . import generations, social

Intent = Literal[
    "ask_romance",
    "ask_family",
    "accept_romance",
    "accept_family",
    "decline_romance",
    "decline_family",
]
INTENTS = get_args(Intent)
PROMPT = (
    " A quieter place can mean migration. Only known deaths confirm losses."
    " Decide what to pass on through teaching, writing, customs or family."
    " Attraction is private and never consent. On a direct say, even a reply,"
    " ask_romance or ask_family sends that invitation. Answer a matching invitation"
    " with accept_romance, decline_romance, accept_family or decline_family."
    " Romance alone never permits parenthood. Anyone may stay single or childless."
)


def observe(w, k, ctx):
    a = w.atlas
    person = w.agents[k]
    profile = a["generations"]["relationships"][k]
    pref = profile["preferences"]
    family = ctx["family"]
    impulses = ctx["personal"]["motivation_now"]
    # Everyone at this site is countable, even when names rotate out of view.
    here = [
        x
        for x, p in w.agents.items()
        if p.location == person.location and x not in a["deaths"]
    ]
    visits = a["continuity"].setdefault(k, {})
    peak = visits[person.location] = max(len(here), visits.get(person.location, 0))
    lost = len(a["agency"][k]["losses"])
    children = sum(w.agents[x].age < 18 for x in here)
    # Absence alone is weak evidence. No world census or unseen deaths.
    concern = min(
        100, round(75 * lost / (lost + len(here)) + 25 * (peak - len(here)) / peak)
    )
    if children:
        concern = round(concern * 0.65)
    impulses["fear_of_extinction"] = concern
    impulses["legacy"] = min(
        100, impulses["legacy"] + round(concern * pref["legacy"] / 150)
    )
    family["community"] = {
        "people_here": len(here),
        "most_seen_here": peak,
        "children_here": children,
        "known_deaths": lost,
    }
    # Remember people actually seen here. Menu rotation alone is not an absence.
    familiar = profile.setdefault("last_seen_here", {})
    earlier = familiar.get(person.location, [])
    losses = a["agency"][k]["losses"]
    absent = [x for x in earlier if x not in here and x not in losses]
    if absent:
        family["away_since_last_visit"] = {x: w.agents[x].name for x in absent[:3]}
    familiar[person.location] = sorted(
        (x for x in ctx["peers"] if profile["ties"].get(x, 0) > 0),
        key=lambda x: (-profile["ties"][x], x),
    )[:4]
    # Interest rises in early adulthood, then tapers without imposing an age cutoff.
    age = person.age
    stage = max(0.35, min(1, 0.65 + (age - 18) * 0.035, 1 - max(0, age - 40) * 0.02))
    urgent = ctx["personal"]["immediate"]["urgent"]
    living = sum(c["alive"] for c in family["children"].values())
    impulses["family"] = min(
        100,
        round(
            pref["children"]
            * stage
            * (1 + concern / 200)
            * max(0, 1 - 0.25 * living)
            * (0.7 if urgent else 1)
        ),
    )
    allowed = [x for x in family["adults"] if generations.eligible(w, k, x)]
    attraction = {}
    for other in allowed:
        strength = profile["ties"].get(other, 0)
        if strength >= 10 and sorted([k, other]) not in a["disputes"]:
            attraction[other] = min(
                100, round(strength * (0.5 + pref["companionship"] / 100))
            )
    if attraction:
        family["attraction"] = dict(
            sorted(attraction.items(), key=lambda item: (-item[1], item[0]))[:3]
        )
    profile["outlook"] = {
        "hour": w.tick,
        "site": person.location,
        **family["community"],
        "family": impulses["family"],
        "concern": concern,
        "legacy": impulses["legacy"],
        "attraction": dict(family.get("attraction", {})),
    }
    family["can_ask"] = allowed
    family["options"] = (
        "Direct say may invite or answer. Choose parent separately with a ready family partner on a work turn."
    )
    if "reply_to" not in ctx:
        family["ready_partners"] = list(family["partners"])


def options(ctx, targets):
    family = ctx["family"]
    invites = ctx["pacts"]["invitations"]
    allowed = set(family["can_ask"]).intersection(targets)
    result = []
    for pact in ("romance", "family"):
        if any(pact not in ctx["pacts"]["active"].get(x, {}) for x in allowed):
            result.append("ask_" + pact)
        if any(invites.get(x, {}).get("pact") == pact for x in allowed):
            result.extend(["accept_" + pact, "decline_" + pact])
    return result


def direct(w, actor, proposal, context, event):
    """An explicit single-recipient speech act uses the regular pact ledger."""
    from .engine import Proposal

    target = proposal.target
    intent = proposal.intent
    if proposal.audience or proposal.also or intent not in options(context, [target]):
        return "invalid_invitation"
    verb, pact = intent.split("_")
    action = {"ask": "invite", "accept": "agree", "decline": "refuse"}[verb]
    args = {}
    if verb == "ask":
        args = {
            "pact": pact,
            "title": "Voluntary family and possible parenthood"
            if pact == "family"
            else "Romantic partnership",
        }
    else:
        invitation = w.agents[actor].invitations.get(target)
        if not invitation or invitation.pact != pact:
            return "no_invitation"
    request = Proposal(action=action, target=target, summary=proposal.summary, **args)
    outcome = social.pact_action(w, actor, request)
    if outcome == "accepted":
        event["relationship_change"] = {
            "action": action,
            "pact": pact,
            "target": target,
        }
    return outcome
