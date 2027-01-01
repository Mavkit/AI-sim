"""006H resource choices. Advice is private and never substitutes an action."""

import re

from . import action_history, dialogue, ecology, resource_actions

PROMPT = (
    " On work turns read resource_choices. Describe the single immediate action"
    " in summary. Keep longer plans in goal or plan. Moving obtains no supplies."
    " If asked to reconsider, choose again from the same options. You may keep"
    " your choice. Only your final decision and speech take effect."
)

HARVEST = {"gather", "fish", "hunt", "collect"}
LABELS = {
    "move": "Move to {item} only. Possible later sources: {source}",
    "gather": "Gather {item} here",
    "fish": "Catch {item} for food here",
    "hunt": "Hunt {item} for food here",
    "collect": "Collect {item} here → {product}",
    "tame": "Spend one food to add {item} to the local herd",
    "tend": "Spend one water to tend {item}",
    "plant": "Plant {item} for a later harvest",
    "reap": "Harvest {item} for food",
    "make": "Make {item} with held materials",
    "consume": "Use one stored {item}",
}


def product(action, item):
    if action in ("fish", "hunt", "reap") or (
        action == "collect" and item in ecology.EDIBLE
    ):
        return "food"
    return item


def guide(ctx, schema, state):
    # Read only what the agent already knows, including uncertain route hints.
    routes = ctx["personal"]["possible_sources_on_adjacent_routes"]
    options = {}
    for variant in schema["anyOf"]:
        props = variant["properties"]
        action = props["action"]["enum"][0]
        if action not in LABELS:
            continue
        field = "resource" if action in ("gather", "consume") else "target"
        options[action + "." + field] = {
            item: LABELS[action].format(
                item=item,
                product=product(action, item),
                source=routes.get(item, "unknown"),
            )
            for item in props[field]["enum"]
        }
    stock = ctx["site"]["stock"]
    return {
        "here": ctx["self"]["location"],
        "depleted_here": sorted(k for k, n in stock.items() if not n),
        "no_local_gather_source": [k for k in ecology.BASIC if k not in stock],
        "depleted_wild_stock": sorted(
            k for k, n in ctx["ecology"]["local"].items() if not n
        ),
        "options": options,
        "recent_results": state.get("choice_lessons", [])[-3:],
    }


def describe(p):
    return " ".join(filter(None, (p.action, p.resource or p.target)))


def message_conflict(ctx, p):
    return dialogue.attribution_conflict(ctx, p) or action_history.conflict(ctx, p)


def conflict(ctx, p):
    """Check specific claims about this turn, never infer intent from a distant goal."""
    if problem := resource_actions.mismatch(ctx, p):
        return problem
    if problem := message_conflict(ctx, p):
        return problem
    if "learning" in ctx:
        experience = ctx["learning"]
        from .archipelago import design_target
        from .scarcity import identify

        target = (
            identify(p.target, p.title, p.message)
            if "local_works" in ctx and p.action == "design"
            else design_target(p.target, p.title, ctx["local"]["design_targets"])
            if p.action == "design"
            else p.target
        )
        matches = experience.get("existing_by_function", {}).get(target, [])
        if p.action == "design" and matches:
            return f"You can see {target} project {matches[0]}. Designing starts another project and adds no work to that one."
        here = ctx["self"]["location"]
        for note in experience.get("setbacks", []):
            if note["attempt"] == [p.action, p.resource or p.target, here]:
                project = ctx["local"]["projects"].get(p.target, {})
                if note["result"] == "needs_wood":
                    required = project.get("materials", {}).get("wood", 1)
                    if (
                        ctx["self"]["inventory"].get("wood", 0)
                        + project.get("reserved_wood", 0)
                        >= required
                    ):
                        continue
                return f"Earlier result here: {note['result']}. Have conditions changed since hour {note['hour']}?"
    if "available_now" in ctx.get("resource_choices", {}):
        return None
    if p.action not in HARVEST | {"move"}:
        return None
    text = p.summary.lower().replace("*", "").replace("`", "")
    item = p.resource or p.target
    here = ctx["self"]["location"]
    site = p.target if p.action == "move" else here
    terrain = site.split("_")[0]
    # Separate the immediate action from explicit later plans.
    now = re.split(r"\b(?:then|later|afterwards|tomorrow)\b", text)[0]
    place = re.search(
        r"\b(?:to|towards?|at|in|from|into|on) (?:the |nearby |local )*"
        r"(beach|forest|fields?|mountain|lake|river)(?:_\d+)?\b",
        now,
    )
    if place and place[1].rstrip("s") != terrain.rstrip("s"):
        return f"{describe(p)} uses {site}. Your summary names {place[1]}."
    if p.action == "move":
        if re.match(r"^(?:gather|collect|harvest|catch|hunt)\b", now):
            return f"Moving to {site} obtains no supplies this turn."
        return None
    if re.search(
        r"\b(?:head|go|move|travel|walk)(?:s|ing|es)? (?:to|towards?|into)\b", now
    ):
        return f"{describe(p)} stays at {here}. Moving requires a separate turn."
    # Explicitly choosing sand for a longer-term purpose is legitimate.
    if re.search(rf"\b{re.escape(item)}s?\b", now):
        return None
    wanted = re.search(
        r"\b(?:gather|collect|fetch|obtain|harvest|catch|hunt|pick up|secure|find|seek)"
        r"(?:s|ing|ed)?\s+(?:some |more |the |nearby |local |for |a |an |up to |one |two |three |\d+ |units? of )*"
        r"(food|water|wood|sand|fish|birds?|crabs?|boars?|deer|rabbits?|shellfish|stone|fibre|herbs|berries)\b",
        now,
    )
    result = product(p.action, item)
    if wanted and wanted[1] != result:
        return f"{describe(p)} yields {result} here. Your summary mentions {wanted[1]}."
    return None


def review(decide, ctx, schema, decoder):
    """One optional second call inside the same native model job and journal entry."""
    from pydantic import ValidationError

    first, usage = decide(ctx, schema)
    try:
        draft = decoder.model_validate_json(first)
    except ValidationError:
        return first, usage  # ordinary invalid proposal handling
    reason = conflict(ctx, draft)
    if not reason:
        return first, usage
    check = {"choice": describe(draft), "summary": draft.summary, "reason": reason}
    final, second = decide({**ctx, "reconsider_choice": check}, schema)
    total = {**second, "choice_review": check}
    for key in (
        "input_tokens",
        "output_tokens",
        "attempts",
        "latency_ms",
        "load_ms",
        "prompt_ms",
        "eval_ms",
    ):
        if key in usage or key in second:
            total[key] = (
                usage[key] + second[key]
                if usage.get(key) is not None and second.get(key) is not None
                else None
            )
    return final, total


def record(state, ctx, event, p):
    reason = conflict(ctx, p)
    if reason:
        event["choice_warning"] = reason
    if (
        not reason
        and "choice_review" not in event["usage"]
        and (p.action not in HARVEST or event["outcome"] == "accepted")
    ):
        return
    note = {
        "hour": event["tick"],
        "site": event["location"],
        "choice": describe(p),
        "summary": p.summary,
        "outcome": event["outcome"],
    }
    if reason:
        note["mismatch"] = reason
    if "choice_review" in event["usage"]:
        note["reconsidered"] = event["usage"]["choice_review"]["reason"]
    if "harvest" in event:
        note["received"] = {event.get("product") or p.resource: event["harvest"]}
    if p.action == "move" and event["outcome"] == "accepted":
        note["moved_to"] = p.target
    state["choice_lessons"] = (state.get("choice_lessons", []) + [note])[-3:]
