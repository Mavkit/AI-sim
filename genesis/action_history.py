"""006K. Feedback from resolved events, separate from intentions and reported speech."""

import re

PROMPT = (
    " Check verified for actual results. Goals, plans, reflections, summaries and messages"
    " are not proof. Say only sends words. Speech with work happens BEFORE the work."
    " Describe future steps as plans until confirmed. To go somewhere choose a listed move."
    " Match every direct greeting to its target ID. Mentioning a third person is fine."
    " If warned, reconsider once. An unresolved conflict withholds the message."
)


def view(w, ctx):
    actor = ctx["id"]
    past = w.atlas["learning"].get(actor, {}).get("verified", {})
    # The model can be asked again after resolution during replay. Freeze this view.
    ctx["local"]["visited"] = list(w.atlas["visited"][actor])
    ctx["intentions_only"] = {"goal": ctx["self"]["goal"], "plan": ctx["self"]["plan"]}
    ctx["verified"] = {
        **past,
        "here_now": ctx["self"]["location"],
        "held_now": {
            **ctx["self"]["inventory"],
            **w.atlas["ecology"]["bags"].get(actor, {}),
        },
        "sheltered_now": ctx["survival"]["sheltered"],
    }


def record(w, e):
    """Keep a bounded personal record. Never store generated prose as a result."""
    p = e.get("proposal")
    if not p:
        return
    k = e["actor"]
    agent = w.agents[k]
    state = w.atlas["learning"].setdefault(k, {}).setdefault("verified", {})
    verb = p["action"]
    ok = e["outcome"] == "accepted"
    row = {
        "hour": w.tick,
        "action": verb,
        "outcome": e["outcome"],
        "ended_at": agent.location,
    }
    if verb == "say":
        row["message_only"] = True
        if ok:
            row["sent_to"] = {
                t: w.agents[t].name for t in e.get("audience", [p["target"]])
            }
        state["last_message_attempt"] = row
    elif e["trigger"] != "reply":
        if verb == "move":
            if ok:
                row["moved_from"] = e["location"]
            else:
                row["attempted_destination"] = p["target"]
        if ok and e.get("harvest"):
            item = e.get("product") or p.get("resource") or p.get("target")
            row["harvested"] = {item: e["harvest"]}
            if verb in {"gather", "fish", "hunt", "collect", "reap"}:
                source = p.get("target") or item
                if source == "offshore_fish":
                    source = "fish"
                state["ever_harvested"] = sorted(
                    set(state.get("ever_harvested", [])) | {item, source}
                )
        if ok and verb == "give":
            row["gave"] = {p["resource"]: w.agents[p["target"]].name}
            state["ever_given"] = sorted(
                set(state.get("ever_given", [])) | {p["resource"]}
            )
        if ok and (
            verb == "settle" or (verb == "make" and p["target"].endswith("shelter"))
        ):
            state["last_shelter_built"] = agent.location
        for field in ("stage", "artifact", "injury", "donated_wood", "levy"):
            if field in e:
                row[field] = e[field]
        state["work_turns"] = (state.get("work_turns", []) + [row])[-4:]
    if e.get("speech_withheld"):
        row["speech_withheld"] = True
    if verb == "say" or e["trigger"] != "reply":
        e["verified_result"] = row


_PLACE = r"(?:the |a )?(beach|forest|fields?|mountain|river|lake)(_\d+)?\b"
_POSITION = re.compile(r"\bi(?: am|'m) (?:now |already )?(?:at|in|on) " + _PLACE)
_ARRIVAL = re.compile(
    r"(?:\bi(?: have|'ve)? (?:just |already )?|^)(?:moved|went|walked|arrived|travelled|traveled|reached) (?:to |at |in )?"
    + _PLACE
)
_COMPLETED = re.compile(
    r"\bi(?: have|'ve)? (?:just |already )?(?:gathered|collected|caught|harvested) "
    r"(?:(?:the|a|some|more|one|two|three|\d+|units? of) )*(wood|water|food|sand|fish|crabs?|shellfish)\b"
)


def claim_conflict(ctx, text):
    facts = ctx["verified"]
    here = facts["here_now"]
    text = text.strip().casefold().replace("’", "'").replace("*", "")
    for pattern in (_POSITION, _ARRIVAL):
        for match in pattern.finditer(text):
            terrain = "fields" if match[1] == "field" else match[1]
            destination = terrain + (match[2] or "")
            places = (
                [here]
                if pattern is _POSITION or match[0].startswith(("i've ", "i have "))
                else ctx["local"]["visited"]
            )
            if not any(
                (site if match[2] else site.split("_")[0]) == destination
                for site in places
            ):
                return f"You are at {here}. The claimed location {destination} conflicts with your travel record. State a plan or choose a legal move."
    for match in re.finditer(
        r"\bi(?: have|'ve)? (?:just |already )?(?:gave|given|handed) (?:you )?(?:some |the )?(food|wood|water)\b",
        text,
    ):
        if match[1] not in facts.get("ever_given", []):
            return f"No recorded gift of {match[1]}. Promising an item does not transfer it."
    for match in _COMPLETED.finditer(text):
        item = match[1].removesuffix("s")
        if item not in facts.get("ever_harvested", []):
            return (
                f"No completed harvest of {item} in your record. Describe it as a plan."
            )
    if (
        re.search(
            r"\bi(?: have|'ve)? (?:just |already )?built (?:a |the )?shelter\b", text
        )
        and "last_shelter_built" not in facts
    ):
        return "You have no recorded shelter build. Talk about the plan or choose work."
    return None


def conflict(ctx, p):
    if "verified" not in ctx:
        return None
    if p.action == "say":
        texts = [p.message, *(r.message for r in p.also), p.summary]
    elif getattr(p, "speech", None):
        texts = [p.speech.message]
    else:
        return None
    for text in texts:
        if warning := claim_conflict(ctx, text):
            return warning
    return None
