"""006K maps explicit model choices to existing simulation verbs without fallback."""

import re

PREFIX = {
    "gather": "gather_",
    "collect": "collect_",
    "fish": "catch_",
    "hunt": "hunt_",
    "move": "move_to_",
    "reap": "reap_",
}
PROMPT = (
    " On work turns choose an exact action from the menu. For named harvests and moves"
    " omit resource and target. Name the immediate resource in summary using its menu spelling."
    " Put future aims in plan. Moving is a separate turn and gives nothing."
    " Stock can change before you act. Earlier sightings and route hints are not guarantees."
    " A conflicting summary gets one retry. An unresolved mismatch yields nothing."
)


def label(verb, item):
    return PREFIX[verb] + item


def decode(data):
    if not isinstance(data, dict) or not isinstance(data.get("action"), str):
        return data
    action = data["action"]
    if action in PREFIX:
        raise ValueError("Choose a resource-specific action")
    for verb, prefix in PREFIX.items():
        if action.startswith(prefix):
            if "resource" in data or "target" in data:
                raise ValueError("Named choices cannot carry a second target")
            field = "resource" if verb == "gather" else "target"
            return {**data, "action": verb, field: action[len(prefix) :]}
    return data


def expand(variants):
    """Keep the engine's legal actions, including speech, goals and repeat rules."""
    for variant in variants:
        props = variant["properties"]
        verb = props["action"]["enum"][0]
        if verb not in PREFIX:
            yield variant
            continue
        field = "resource" if verb == "gather" else "target"
        for item in props[field]["enum"]:
            fields = {k: v for k, v in props.items() if k != field}
            fields["action"] = {"enum": [label(verb, item)]}
            yield {
                **variant,
                "properties": fields,
                "required": [k for k in variant["required"] if k != field],
            }


def guide(base, state):
    options = base["options"]
    actions = {}
    for field in list(options):
        verb = field.split(".")[0]
        if verb not in PREFIX:
            continue
        for item, description in options.pop(field).items():
            actions[label(verb, item)] = description
    unavailable = {
        item: "depleted here"
        for item in base["depleted_here"] + base["depleted_wild_stock"]
    }
    unavailable.update(
        {item: "no local source" for item in base["no_local_gather_source"]}
    )
    remembered = {}
    for loc, entry in sorted(
        state["resources"].items(), key=lambda pair: (-pair[1]["hour"], pair[0])
    ):
        if loc == base["here"]:
            continue
        for item, n in {**entry["stock"], **entry.get("wild", {})}.items():
            if n and item not in remembered:
                remembered[item] = {"site": loc, "hour": entry["hour"], "then": n}
    return {
        "here": base["here"],
        "available_now": actions,
        "unavailable": unavailable,
        "previously_seen": remembered,
        "other_options": options,
        "recent_results": base["recent_results"],
    }


def mismatch(ctx, p):
    if (
        "resource_choices" not in ctx
        or "available_now" not in ctx["resource_choices"]
        or p.action not in PREFIX
    ):
        return None
    item = p.resource or p.target
    chosen = label(p.action, item)
    if item == "offshore_fish":
        item = "offshore fish"
    here = ctx["self"]["location"]
    text = re.sub(r"[*`_]", " ", p.summary.casefold())
    now = re.split(r"\b(?:then|later|afterwards|tomorrow|next turn)\b", text)[0]
    if item == "offshore fish":
        now = re.sub(r"\bfish offshore\b", "offshore fish", now)
    # An explicit future goal never causes a change to the selected resource.
    place = re.search(
        r"\b(?:to|towards?|at|in|from|into|on) (?:the |nearby |local )*(beach|forest|fields?|mountain|lake|river)\b",
        now,
    )
    site = item if p.action == "move" else here
    if place and place[1].rstrip("s") != site.split("_")[0].rstrip("s"):
        return f"{chosen} uses {site}. Your summary names {place[1]}."
    if p.action == "move":
        if re.match(
            r"^\s*(?:gather|collect|harvest|catch|hunt|pick|fetch)(?:ing|s)?\b", now
        ):
            return f"{chosen} travels only. Harvesting takes another turn."
        return None
    if re.search(
        r"\b(?:head|go|move|travel|walk)(?:s|ing|es)? (?:to|towards?|into)\b", now
    ):
        return f"{chosen} stays at {here}. Moving is a separate choice."
    # Make the resource being harvested explicit. A mention only in a later
    # purpose (e.g. 'gather wood to build a sand box') is not confirmation.
    direct = re.search(
        r"\b(?:gather|collect|fetch|catch|hunt|harvest|take|pick up|reap)(?:s|ing|ed)?\s+"
        r"(?:(?:a|an|the|some|more|wild|nearby|fresh|local|up to|one|two|three|\d+|units? of)\s+)*"
        r"(wood|water|sand|food|crabs?|offshore fish|fish|shellfish|birds?|boars?|rabbits?|deer|stone|clay|fibre|herbs|grain|berries|vegetables|fruit|iron|copper|gold|coal|bamboo)\b",
        now,
    )
    if p.action == "fish" and item == "fish" and re.search(r"\boffshore\b", now):
        return "catch_fish uses shore stock. Offshore fishing requires its own available action."
    if direct and direct[1] not in (item, item + "s"):
        return f"{chosen} targets {item}, while the summary requests {direct[1]}. Choose one immediate action."
    immediate = re.split(
        r"\b(?:for|so that|in order to|to build|to make|to help)\b", now
    )[0]
    if not re.search(rf"\b{re.escape(item)}s?\b", immediate):
        return f"{chosen} selects {item} here. Name that resource in the immediate summary or choose another action."
    return None
