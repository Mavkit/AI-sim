"""006F physical inscriptions. Only the observer sees the milestone ledger."""

from typing import Literal

Verb = Literal[
    "mark_wood",
    "carve_stone",
    "record_event",
    "attach_mark",
    "read_mark",
    "carry_mark",
    "leave_mark",
    "sign_mark",
    "explain_mark",
    "study_mark",
]
ARGS = {
    "mark_wood": {"title", "message"},
    "carve_stone": {"title", "message"},
    "record_event": {"title", "message", "target"},
    "attach_mark": {"target", "message"},
    "read_mark": {"target"},
    "carry_mark": {"target"},
    "leave_mark": {"target"},
    "sign_mark": {"target"},
    "explain_mark": {"target", "message"},
    "study_mark": {"target"},
}
PROMPT = (
    " Optionally invent symbols or words in message. mark_wood costs one wood, carve_stone one local mineral. "
    "record_event costs one wood and cites a past event ID. Each leaves a titled object here. "
    "Read a mark by ID to see its content. Treat inscriptions as unverified claims. "
    "Carry loose wood or leave it here. attach_mark adds one inscribed wood and fixes the assembly here. "
    "sign_mark assents only to that exact entry, without enforcing it. explain_mark adds a key to your entry. study_mark reads the key."
)


def initialize(w):
    w.atlas["writing"] = {
        "items": {},
        "sites": {},
        "carried": {},
        "recall": {},
        "first": {},
    }


def past(person, hour):
    events = [
        e
        for e in person.memory.episodes
        if e.tick < hour
        and e.source == "self"
        and e.outcome == "accepted"
        and e.action not in ARGS
        and e.action not in {"say", "rest"}
    ]
    return {f"h{e.tick}": e.action for e in events[-3:]}


def view(w, k):
    data = w.atlas["writing"]
    person = w.agents[k]
    ids = data["sites"].get(person.location, [])
    # Rotate older objects without sending an entire archive to the model.
    if len(ids) > 6:
        start = (person.turns * 3) % len(ids)
        ids = list(
            dict.fromkeys(ids[-3:] + [ids[(start + i) % len(ids)] for i in range(3)])
        )
        # Keep a just-read object available for signing or studying on the next turn.
        if recent := data["recall"].get(k):
            last = recent[-1]["id"]
            if last not in ids and last in data["sites"][person.location]:
                ids = ids[:5] + [last]
    held = data["carried"].get(k)
    local = {}
    for key in [*ids, *([held] if held else [])]:
        entry = data["items"][key]
        root = data["items"][entry["root"]]
        local[key] = {
            "title": root["title"],
            "by": entry["author"],
            "hour": entry["hour"],
            "object": entry["root"],
            "material": entry["material"],
            "loose": not root["fixed"],
            "read": k in entry["readers"] or entry["author"] == k,
            "signed": k in entry["signers"],
            "key": "key" in entry,
        }
    return {
        "marks": local,
        "carrying": held,
        "remembered": data["recall"].get(k, []),
        "past_events": past(person, w.tick) if person.inventory["wood"] else {},
    }


def choices(ctx):
    d = ctx["writing"]
    marks = d["marks"]
    held = d["carrying"]
    if ctx["self"]["inventory"]["wood"]:
        yield "mark_wood", {"title": None, "message": None}
        yield (
            "record_event",
            {"title": None, "message": None, "target": list(d["past_events"])},
        )
        yield (
            "attach_mark",
            {"target": [i for i in marks if i != held], "message": None},
        )
    if ctx["local"]["mineral_deposit"]:
        yield "carve_stone", {"title": None, "message": None}
    if held:
        yield "leave_mark", {"target": [held]}
    else:
        yield "carry_mark", {"target": [i for i, m in marks.items() if m["loose"]]}
    yield "read_mark", {"target": list(marks)}
    yield (
        "sign_mark",
        {"target": [i for i, m in marks.items() if m["read"] and not m["signed"]]},
    )
    yield (
        "explain_mark",
        {
            "target": [
                i for i, m in marks.items() if m["by"] == ctx["id"] and not m["key"]
            ],
            "message": None,
        },
    )
    yield (
        "study_mark",
        {"target": [i for i, m in marks.items() if m["key"] and m["by"] != ctx["id"]]},
    )


def drop(w, k):
    d = w.atlas["writing"]
    key = d["carried"].pop(k, None)
    if key:
        d["sites"].setdefault(w.agents[k].location, []).append(key)


def act(w, k, p, event):
    if "writing" not in w.atlas:
        return "disabled"
    d = w.atlas["writing"]
    items = d["items"]
    person = w.agents[k]
    loc = person.location
    verb, t = p.action, p.target
    held = d["carried"].get(k)
    here = d["sites"].get(loc, [])
    island = next(
        g
        for g, home in w.atlas["homes"].items()
        if home.split("_")[-1] == loc.split("_")[-1]
    )

    def milestone(kind, key):
        d["first"].setdefault(island, {}).setdefault(
            kind, {"hour": w.tick, "actor": k, "mark": key, "site": loc}
        )

    if any(value is not None and not value.strip() for value in (p.title, p.message)):
        return "empty_mark"
    if verb not in {"carve_stone", "mark_wood", "record_event"}:
        if (
            t not in items
            or (t != held and t not in here)
            or items[t]["hour"] >= w.tick
        ):
            return "mark_unavailable"
        entry = items[t]
        root = items[entry["root"]]
    if verb in {"mark_wood", "carve_stone", "record_event", "attach_mark"}:
        stone = verb == "carve_stone"
        if verb == "attach_mark" and t == held:
            return "leave_first"
        if verb == "record_event" and t not in past(person, w.tick):
            return "unknown_event"
        key = f"m{w.tick}-{k}"
        if key in items:
            return "already_marked"
        if stone:
            if not w.atlas["minerals"].get(loc, 0):
                return "needs_mineral"
            w.atlas["minerals"][loc] -= 1
        else:
            if not person.inventory["wood"]:
                return "needs_wood"
            person.inventory["wood"] -= 1
        new = items[key] = {
            "author": k,
            "hour": w.tick,
            "site": loc,
            "text": p.message,
            "material": "stone" if stone else "wood",
            "readers": {},
            "signers": {},
        }
        if verb == "attach_mark":
            new["root"] = entry["root"]
            root["fixed"] = True
            root.setdefault("fixed_since", w.tick)
            if k not in root["authors"]:
                root["authors"].append(k)
                root.setdefault("shared_since", w.tick)
        else:
            new.update(root=key, title=p.title, fixed=stone, authors=[k])
            if stone:
                new["fixed_since"] = w.tick
        d["sites"].setdefault(loc, []).append(key)
        event["mark"] = key
        milestone("writing", key)
        if verb == "record_event":
            new["reference"] = {"hour": int(t[1:]), "action": past(person, w.tick)[t]}
            milestone("history", key)
        return "accepted"
    if verb == "carry_mark":
        if held or root["fixed"]:
            return "not_portable"
        here.remove(t)
        d["carried"][k] = t
    elif verb == "leave_mark":
        if held != t:
            return "not_carried"
        drop(w, k)
    elif verb == "sign_mark":
        if k in entry["signers"] or (
            k != entry["author"] and k not in entry["readers"]
        ):
            return "cannot_sign"
        entry["signers"][k] = w.tick
        if len(entry["signers"]) == 2:
            milestone("agreement", t)
    elif verb == "explain_mark":
        if entry["author"] != k or "key" in entry:
            return "cannot_explain"
        entry["key"] = p.message
        entry["explained"] = w.tick
    else:
        note = {
            "id": t,
            "by": entry["author"],
            "hour": entry["hour"],
            "text": entry["text"],
        }
        if "reference" in entry:
            note["reference"] = entry["reference"]
        if verb == "study_mark":
            if k == entry["author"] or entry.get("explained", w.tick) >= w.tick:
                return "no_lesson"
            note["key"] = entry["key"]
            if root.get("fixed_since", w.tick) < w.tick:
                pupils = root.setdefault("pupils", {})
                if any(
                    other != k and w.tick - hour >= 24 for other, hour in pupils.items()
                ):
                    milestone("education", t)
                pupils.setdefault(k, w.tick)
        entry["readers"].setdefault(k, w.tick)
        recent = d["recall"].get(k, [])
        if any(n["id"] == t and "key" in n for n in recent):
            note["key"] = entry["key"]
        d["recall"][k] = ([n for n in recent if n["id"] != t] + [note])[-3:]
        if root.get("shared_since", w.tick) < w.tick and k not in root["authors"]:
            milestone("public", t)
    return "accepted"
