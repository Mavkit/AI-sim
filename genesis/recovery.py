"""Sleep, illness and observable distress for 006K only."""

PROMPT = (
    " At dusk you sleep automatically for 8 hours unless you choose stay_awake=true"
    " for the next 4 hours. At midnight you can extend that choice. Rest is physical"
    " sleep. Silence only declines a reply. At 100 fatigue you must sleep."
    " Food and water needs continue during sleep. Nearby symptoms are observable, not requests."
)


def night_hours(hour):
    # The work day opens at H1. Nights begin after H17, with a second choice at H21.
    return {17: 8, 21: 4}.get(hour % 24, 0)


def bedtime(w):
    n = night_hours(w.tick)
    if not n:
        return
    a = w.atlas
    for k, v in a["survival"]["people"].items():
        if k in a["deaths"] or w.agents[k].age < 18 or v.get("awake_choice") == w.tick:
            continue
        if not v["sleep"]:
            v["sleep_kind"] = "night"
        v["sleep"] = max(v["sleep"], n)


def tick(w, k, v, asleep, stressed):
    if asleep:
        v["hours_slept"] = v.get("hours_slept", 0) + 1
    if not v["sleep"]:
        v.pop("sleep_kind", None)
    if v["fatigue"] >= 100 and not asleep:
        v["sleep"] = 4
        v["sleep_kind"] = "exhaustion"
        v["forced_sleeps"] = v.get("forced_sleeps", 0) + 1
        w.agents[k].routine = None
    # A short stress spike clears without a lasting penalty. Direct damage still applies.
    v["stress_hours"] = v.get("stress_hours", 0) + 1 if stressed else 0
    if v["stress_hours"] > 4:
        v["illness"] = min(100, v["illness"] + 1)
    elif not stressed:
        v["illness"] = max(0, v["illness"] - (3 if asleep else 1))


def symptoms(p, v, early=False):
    result = []
    for item, label in (("water", "thirst"), ("food", "hunger")):
        if p.needs[item] >= (55 if early else 85):
            result.append("critical " + label if p.needs[item] == 100 else label)
    if v["fatigue"] >= 85:
        result.append("exhaustion")
    if v["exposure"] >= 85:
        result.append("exposure")
    if v["illness"] >= 35:
        result.append("illness")
    if v["health"] <= 25:
        result.append("failing health")
    if early:
        if 60 <= v["fatigue"] < 85:
            result.append("tired")
        if 25 < v["health"] <= 65 or 15 <= v["illness"] < 35:
            result.append("weakness")
        if 60 <= v["exposure"] < 85:
            result.append("exposed")
    return result


def view(w, k, ctx):
    people = w.atlas["survival"]["people"]
    v = ctx["survival"]
    if "reply_to" not in ctx and (hours := night_hours(w.tick)):
        v["night_sleep_after_turn"] = hours
        w.agents[k].routine = None
    signs = {
        x: items
        for x in ctx["peers"]
        if (items := symptoms(w.agents[x], people[x], "aid" in w.atlas))
    }
    if signs:
        ctx["personal"]["visible_distress"] = list(signs)
        ctx["personal"]["symptoms_nearby"] = signs
    danger = ctx["personal"]["immediate"]
    warnings = []
    if damage := danger["damage_per_hour_at_current_levels"]:
        warnings.append(
            f"Losing {damage} health/hour. Death in about {danger['hours_to_death_if_unchanged']} hours if unchanged."
        )
    for item in ("water", "food"):
        left = danger.get(item + "_hours_to_critical_without_supply")
        if left is not None and left <= 12:
            source = "gather_" + item
            if ctx["site"]["stock"].get(item):
                hint = source + " here"
            else:
                routes = [
                    r
                    for r in ctx["site"]["routes"]
                    if item
                    in ctx["personal"]
                    .get("possible_sources_on_adjacent_routes", {})
                    .get(r, "")
                ]
                hint = (
                    "possible sources " + ", ".join(routes)
                    if routes
                    else "seek supplies or ask for help"
                )
            warnings.append(
                f"No {item} held. Critical in {left}h at current rate. On work turns: {hint}."
            )
    if v["fatigue"] >= 85:
        warnings.append("Exhaustion. Rest on a work turn or risk forced sleep.")
    if v["illness"] >= 35:
        warnings.append(
            "Illness damages health at 50. Reduce severe needs and exposure. Sleep speeds recovery."
        )
    if warnings:
        ctx["priority"]["warning"] = " ".join(warnings)
        danger["urgent"] = True
        w.agents[k].routine = None
