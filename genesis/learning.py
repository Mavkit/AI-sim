"""006I. Bounded personal records, local observation and voluntary project supplies."""

PROMPT = (
    " Choose your own ends. On work turns consult learning. You may write or revise plan as short steps separated by >, or clear with none."
    " Remember promises via intent promise, close with resolve. Reconsider failures if conditions haven't changed."
    " Design starts a separate project. Test your proposal or assist another here, then the owner can produce a validated project."
    " Supply donates one wood to a project for its next test or production. Giving to a person is separate."
    " Practice improves yields or test odds. Nobody owes resources or work."
)

PRACTICE = {"gather", "fish", "hunt", "collect"}


def state(w, k):
    return w.atlas["learning"].setdefault(k, {})


def skill(w, k, task):
    return w.atlas.get("learning", {}).get(k, {}).get("practice", {}).get(task, 0)


def bonus(w, k, action):
    return int(skill(w, k, action) >= 3)


def remember_words(w, note):
    if note["intent"] not in {"promise", "accept", "resolve"}:
        return
    for k in note["people"]:
        s = state(w, k)
        promises = s.get("commitments", [])
        if note["intent"] == "resolve":
            promises = [
                n
                for n in promises
                if n["people"] != note["people"] or n["hour"] >= note["hour"]
            ]
        else:
            promises = [n for n in promises if n != note]
            promises.append(note.copy())
        s["commitments"] = promises[-6:]


def snapshot(project):
    return {
        key: project[key]
        for key in ("function", "location", "stage", "effort", "required")
    }


def view(w, k, ctx):
    s = w.atlas["learning"].get(k, {})
    agent = w.agents[k]
    result = {"commitments": s.get("commitments", [])[-3:]}
    if "reply_to" in ctx:
        return result
    local = ctx["local"]["projects"]
    carried = {
        key: [
            item
            for item in ("food", "water", "wood")
            if w.agents[key].inventory.get(item)
        ]
        for key in ctx["peers"]
        if key not in w.atlas["deaths"] and key not in w.atlas["passages"]
    }
    known = s.get("projects", {})
    result.update(
        visible_supplies=carried,
        steps=[part.strip() for part in (agent.plan or "").split(">") if part.strip()],
        practice=s.get("practice", {}).copy(),
        setbacks=s.get("setbacks", [])[-4:],
        last_seen_projects={
            i: v
            for i, v in sorted(
                known.items(), key=lambda pair: (-pair[1]["seen"], pair[0])
            )
            if i not in local
        },
        existing_by_function={},
    )
    # Off-site recollections are historical. Only currently visible projects are actionable.
    for i, project in local.items():
        if project["stage"] in ("proposed", "validated", "produced", "reproducible"):
            result["existing_by_function"].setdefault(project["function"], []).append(i)
    return result


def record(w, k, ctx, e, p):
    s = state(w, k)
    agent = w.agents[k]
    if p.plan:
        agent.plan = "" if p.plan.strip().casefold() == "none" else p.plan
    elif e.get("goal_change") == "":
        agent.plan = ""
    known = s.setdefault("projects", {})
    for i, project in ctx["local"]["projects"].items():
        known[i] = {**snapshot(project), "seen": w.tick}
    if e.get("project") in w.atlas["projects"]:
        i = e["project"]
        known[i] = {**snapshot(w.atlas["projects"][i]), "seen": w.tick}
    s["projects"] = dict(
        sorted(known.items(), key=lambda pair: (pair[1]["seen"], pair[0]))[-6:]
    )
    key = [p.action, p.resource or p.target, e["location"]]
    setbacks = s.get("setbacks", [])
    old = next((n for n in setbacks if n["attempt"] == key), {})
    setbacks = [n for n in setbacks if n["attempt"] != key]
    if e["outcome"] != "accepted":
        setbacks.append(
            {
                "attempt": key,
                "result": e["outcome"],
                "count": old.get("count", 0) + 1,
                "hour": w.tick,
            }
        )
    elif e.get("stage") == "failed":
        setbacks.append(
            {"attempt": key, "result": "failed test", "count": 1, "hour": w.tick}
        )
    elif (p.action in PRACTICE and e.get("harvest")) or p.action in (
        "assist",
        "test",
        "produce",
    ):
        task = (
            p.action
            if p.action in PRACTICE
            else w.atlas["projects"][p.target]["function"]
            if p.target in w.atlas["projects"]
            else p.target
        )
        practice = s.setdefault("practice", {})
        practice[task] = min(3, practice.get(task, 0) + 1)
        e["practice"] = {task: practice[task]}
    s["setbacks"] = setbacks[-8:]


def can_supply(project):
    return project["stage"] in {"proposed", "validated"} and project.get(
        "materials", {}
    ).get("wood", 0) > project.get("reserved_wood", 0)


def supply(w, k, target, e):
    if "learning" not in w.atlas:
        return "disabled"
    project = w.atlas["projects"].get(target)
    agent = w.agents[k]
    if (
        not project
        or project["location"] != agent.location
        or project["hour"] >= w.tick
        or not can_supply(project)
    ):
        return "unavailable"
    if not agent.inventory.get("wood"):
        return "needs_wood"
    agent.inventory["wood"] -= 1
    donors = project.setdefault("wood_donors", {})
    donors[k] = donors.get(k, 0) + 1
    project["reserved_wood"] = project.get("reserved_wood", 0) + 1
    e.update(project=target, donated_wood=1, stage=project["stage"])
    return "accepted"
