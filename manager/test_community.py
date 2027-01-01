import json

import pytest

from genesis.__main__ import VERSION
from genesis.engine import Proposal, advance, apply
from genesis.report import metrics
from genesis.world import island

from . import server, studies
from .matched import matched


@pytest.fixture
def config(monkeypatch):
    monkeypatch.setattr(
        studies,
        "qualify",
        lambda names: ({k: "pin" for k in names}, {k: 100 for k in names}),
    )

    def build(template="006B", n=2):
        return studies.compile_study(
            studies.Study(
                template=template,
                inhabitants=n,
                islands=["one", "two"],
                duration_hours={"006E": 800, "006F": 24000, "006G": 24000}.get(
                    template, 168
                ),
            ),
            server.BASE,
        )[0][0]

    return build


class Script:
    def __init__(self, c, target="a002", reply="say"):
        self.c = c
        self.target = target
        self.reply = reply

    def decide(self, ctx, schema):
        key = ctx["id"]
        p = {"action": "rest", "summary": "wait"}
        if "reply_to" in ctx and key == "a001" and "discussion" in ctx:
            pass
        elif "reply_to" in ctx:
            assert ctx["reply_to"] == ["a001"]
            messages = (
                ctx["discussion"]["recent"]
                if "discussion" in ctx
                else ctx["social_life"]["recent_messages"]
            )
            assert messages[0]["text"] == "Build a boat?"
            assert {v["properties"]["action"]["enum"][0] for v in schema["anyOf"]} == {
                "say",
                "rest",
            }
            if self.reply == "say":
                p.update(action="say", target="a001", message="Yes")
            elif self.reply == "gather":
                p.update(action="gather", resource="wood")
        elif key == "a001" and self.target and "social_life" in ctx:
            p.update(
                action="gather",
                resource="wood",
                speech={"target": self.target, "message": "Build a boat?"},
            )
            if "available_now" in ctx.get("resource_choices", {}):
                p.pop("resource")
                p.update(action="gather_wood", summary="Gather wood")
        return json.dumps(p), {
            "model": self.c.model_for(key),
            "digest": "pin",
            "input_tokens": 20,
            "output_tokens": 10,
        }


class History:
    def __init__(self, **configs):
        self.configs = configs
        self.rows = {}
        for uid, c in configs.items():
            w = island(c)
            rows = [(0, w.model_dump(mode="json"), [])]
            for i in range(1, 6):
                w, events = advance(w, c, Script(c))
                rows.append((i, w.model_dump(mode="json"), events))
            self.rows[uid] = json.loads(json.dumps(rows, sort_keys=True))

    def load(self, uid, tick):
        return {
            "version": VERSION,
            "experiment": self.configs[uid].model_dump(mode="json"),
        }, self.rows[uid][tick][1]

    def history(self, uid, end):
        return self.rows[uid][: end + 1]

    def events(self, uid, through):
        return [e for _, _, events in self.history(uid, through) for e in events]


def test_matched_social_replay_and_counts(config):
    db = History(a=config("006"), b=config())
    assert "community" not in db.load("a", 0)[1]["atlas"]
    state = db.load("b", 2)[1]
    life = state["atlas"]["community"]
    assert life["a002"]["acquaintances"] == {"a001": 2}
    assert life["a001"]["inbox"]["a002"]["text"] == "Yes"
    assert state["agents"]["a001"]["inventory"]["wood"] == 1
    assert db.rows["b"][3][2] == []
    m = metrics(state, db.events("b", 2))
    assert (m["messages"], m["decisions"]) == (2, 5)
    result = matched(db, "a", "b", 5)
    assert result["social_pair"]
    delta = result["transitions"][0]["mean_delta"]
    assert (delta["messages"], delta["reply_turns"]) == (1.5, 0.5)
    db.rows["b"][0][1]["agents"]["a001"]["age"] += 1
    with pytest.raises(ValueError, match="founder"):
        matched(db, "a", "b", 5)


def test_silence_distance_and_reply_limits(config):
    c = config()
    w = island(c)
    for target in (None, "a003"):
        state, events = advance(w, c, Script(c, target))
        assert not state.atlas["community"]["a001"]["acquaintances"]
        assert state.atlas["next_round_size"] == 0
        if target:
            assert events[0]["outcome"] == "invalid_recipient"
    state, _ = advance(w, c, Script(c))
    assert state.atlas["next_round_size"] == 1
    for reply, outcome in (("gather", "unavailable"), ("rest", "accepted")):
        after, events = advance(state, c, Script(c, reply=reply))
        assert len(events) == 1 and events[0]["outcome"] == outcome
        assert after.agents["a002"].inventory == state.agents["a002"].inventory
        assert after.atlas["next_round_size"] == 0


def test_founder_variety_and_cooperation(config):
    w = island(config(n=20))
    assert len({p.ambition for p in w.agents.values()}) == 10
    assert w.agents["a001"].traits == w.agents["a021"].traits
    assert (
        apply(
            w,
            "a001",
            Proposal(
                action="design",
                title="Cache",
                target="storage",
                message="Measure capacity",
                summary="build",
            ),
        )
        == "accepted"
    )
    w.tick += 1
    w.agents["a002"].inventory["wood"] = 1
    assert (
        apply(w, "a002", Proposal(action="assist", target="a001-0", summary="help"))
        == "accepted"
    )
    assert w.atlas["projects"]["a001-0"]["effort"] == 2


def test_rotating_crowd_keeps_sender_and_preserves_baseline_traits(config):
    c = config(n=20)
    w = island(c)
    base = island(config("006", n=20))
    for key, agent in w.agents.items():
        assert base.agents[key].traits.items() <= agent.traits.items()
    after, _ = advance(w, c, Script(c))
    final, events = advance(after, c, Script(c))
    assert events[0]["observation"]["reply_to"] == ["a001"]
    assert events[0]["outcome"] == "accepted"
    assert (
        final.atlas["community"]["a002"]["loneliness"]
        < w.atlas["community"]["a002"]["loneliness"]
    )


def test_three_matched_designs_and_survival_privacy(config):
    db = History(a=config("006"), b=config(), c=config("006C"))
    for first, second in (("a", "c"), ("b", "c"), ("c", "b")):
        assert matched(db, first, second, 5)["social_pair"]
    for uid in ("a", "b"):
        assert "survival" not in db.rows[uid][0][1]["atlas"]
    state = db.rows["c"][0][1]
    assert state["atlas"]["community"] == db.rows["b"][0][1]["atlas"]["community"]
    assert state["sites"] != db.rows["b"][0][1]["sites"]
    for e in db.events("c", 5):
        if e["source"] == "model":
            assert "local_capacity" in e["observation"]["survival"]
            assert "people" not in e["observation"]["survival"]
    assert db.rows["c"][2][1]["atlas"]["survival"]["people"]["a002"]["sleep"] == 3


def test_006c_needs_shelter_treatment_and_regrowth(config):
    from genesis import survival

    c = config("006C")
    w = island(c)
    s = w.atlas["survival"]
    p = w.agents["a001"]
    v = s["people"]["a001"]
    p.needs.update(food=48, water=47)
    survival.tick_person(w, "a001")
    assert p.needs == {"food": 0, "water": 0}
    assert p.inventory["food"] == p.inventory["water"] == 1
    s["weather"][p.location.split("_")[1]] = "storm"
    survival.tick_person(w, "a001")
    assert v["exposure"] == 5
    audit = {}
    assert (
        apply(
            w,
            "a001",
            Proposal(action="gather", resource="wood", summary="build"),
            audit=audit,
        )
        == "accepted"
    )
    assert audit["harvest"] == 3
    w.tick = 24
    survival.environment(w)
    assert s["renewed"][p.location]["wood"] == 1
    assert w.sites[p.location].stock["wood"] == s["capacity"][p.location]["wood"] - 2
    v["illness"] = 60
    v["fatigue"] = 60
    w, events = advance(w, c, Script(c, target=None))
    assert any(e.get("treatment_water") == 1 for e in events)
    v = w.atlas["survival"]["people"]["a001"]
    assert v["illness"] == 20
    w.atlas["survival"]["shelters"].append(p.location)
    w.atlas["survival"]["weather"][p.location.split("_")[1]] = "storm"
    survival.tick_person(w, "a001")
    assert v["fatigue"] < 60 and v["illness"] < 20 and v["exposure"] < 5


def test_006c_starvation_and_extinction_replay(config):
    from genesis.replay import Recorded

    c = config("006C")
    w = island(c)
    w.agents["a001"].inventory["food"] = 0
    w.agents["a001"].needs["food"] = 100
    w.atlas["survival"]["people"]["a001"]["health"] = 1
    seen = []
    for _ in range(168):
        prev = w
        w, events = advance(w, c, Script(c, target=None))
        if any(e["proposal"]["action"] == "death" for e in events):
            assert advance(prev, c, Recorded(events)) == (w, events)
        seen.extend(e["actor"] for e in events if e["proposal"]["action"] == "death")
    assert sorted(seen) == sorted(w.agents)
    assert w.atlas["survival"]["causes"]["a001"]["cause"] == "starvation"
    assert w.atlas["survival"]["days"][-1]["samples"][""]["health"] is None
    assert w.atlas["next_round_size"] == 0


def test_006c_family_pact_and_child(config):
    from genesis.engine import take_turn

    c = config("006C")
    w = island(c)
    w.tick = 1
    assert (
        apply(
            w,
            "a001",
            Proposal(
                action="invite",
                target="a002",
                pact="family",
                title="Home",
                summary="invite",
            ),
        )
        == "accepted"
    )
    w.tick = 2
    assert (
        apply(w, "a002", Proposal(action="agree", target="a001", summary="agree"))
        == "accepted"
    )
    assert (
        apply(w, "a001", Proposal(action="parent", target="a002", summary="family"))
        == "no_family"
    )
    c = c.model_copy(
        update={"geography": c.geography.model_copy(update={"growth": True})}
    )
    w.atlas["rules"]["growth"] = True
    w.tick = 5

    class Parent:
        def decide(self, *args):
            return '{"action":"parent","target":"a002","summary":"family"}', {
                "input_tokens": 10,
                "output_tokens": 5,
            }

    e = take_turn(w, c, "a001", Parent())
    child = e["birth"]
    assert child in w.atlas["community"] and child in w.atlas["survival"]["people"]
    assert w.agents[child].age == 0
    assert (
        apply(w, "a001", Proposal(action="parent", target="a002", summary="family"))
        == "too_soon"
    )


def test_generations_match_each_previous_design(config):
    db = History(d=config("006D"), a=config("006"), b=config("006B"), c=config("006C"))
    for other in ("a", "b", "c"):
        assert matched(db, other, "d", 5)["social_pair"]
    assert db.rows["d"][0][1]["sites"] == db.rows["c"][0][1]["sites"]
    assert (
        db.rows["d"][4][1]["agents"]["a001"]["age"]
        == db.rows["c"][4][1]["agents"]["a001"]["age"] + 1
    )
    with pytest.raises(ValueError, match="growth"):
        studies.Study(template="006D", geography={"growth": False})


class FamilyScript:
    def __init__(self, c, choices):
        self.c = c
        self.choices = choices

    def decide(self, ctx, schema):
        k = ctx["id"]
        action = self.choices.get((ctx["hour"], k), {"action": "rest"})
        return json.dumps({**action, "summary": "test"}), {
            "input_tokens": 10,
            "output_tokens": 3,
            "model": self.c.model_for(k),
            "digest": "pin",
        }


@pytest.mark.parametrize("template", ["006D", "006E"])
def test_child_care_maturation_and_inheritance(config, template):
    from genesis import archipelago, generations
    from genesis.replay import Recorded
    from genesis.world import World

    c = config(template)
    w = island(c)
    loc = w.agents["a001"].location
    dest = w.sites[loc].routes[0]
    script = FamilyScript(
        c,
        {
            (1, "a001"): {
                "action": "invite",
                "pact": "family",
                "title": "Home",
                "target": "a002",
            },
            (5, "a002"): {"action": "agree", "target": "a001"},
            (9, "a001"): {"action": "parent", "target": "a002"},
            (13, "a001"): {"action": "move", "target": dest},
            (13, "a002"): {"action": "move", "target": dest},
        },
    )
    for k in ("a001", "a002"):
        w.agents[k].inventory.update(food=25, water=25)
        w.agents[k].age = 20
    child = "a005"
    for hour in range(1, 82):
        prev = w
        w, events = advance(w, c, script)
        if hour in (9, 13, 81):
            assert advance(
                World.model_validate_json(prev.model_dump_json()), c, Recorded(events)
            ) == (w, events)
        if hour == 13:
            assert w.agents[child].location == dest
            assert any(e["trigger"] == "family" for e in events)
        if hour == 80:
            assert w.agents[child].turns == 0
    if template == "006E":
        assert w.agents[child].name != child and child in w.atlas["dialogue"]
        assert len({a.name for a in w.agents.values()}) == len(w.agents)
    assert w.agents[child].age == 18 and w.agents[child].turns == 1
    assert c.model_for(child) == c.model_for("a001")
    g = w.atlas["generations"]
    assert g["care"][child]["water"] > 0 and g["depth"][child] == 2
    assert not generations.eligible(w, child, "a002")
    assert (
        apply(w, "a001", Proposal(action="parent", target="a002", summary="family"))
        == "accepted"
    )
    other = g["children"]["a001"][-1]
    assert not generations.eligible(w, child, other)
    w.agents[child].location = loc
    w.agents["a001"].inventory["wood"] = 5
    archipelago.death(w, "a001", "End of lifespan")
    estate = g["estates"]["a001"]
    assert estate["collected"] == {other: 81}
    assert w.agents[other].inventory["wood"] == 2
    assert w.agents["a001"].inventory["wood"] == 0
    w.agents[child].location = dest
    archipelago.sight(w, child, {})
    generations.collect(w, child)
    assert w.agents[child].inventory["wood"] == 3
    assert estate["collected"][child] == 81


@pytest.mark.parametrize("action", ["yield_claim", "contest"])
def test_conflict_risk_and_peaceful_resolution(config, action):
    from genesis.replay import Recorded

    c = config("006D")
    w = island(c)
    script = FamilyScript(
        c,
        {
            (1, "a001"): {"action": "dispute", "target": "a002"},
            (5, "a001"): {"action": action, "target": "a002"},
        },
    )
    for _ in range(4):
        w, _ = advance(w, c, script)
    for k in ["a001", "a002"]:
        w.atlas["survival"]["people"][k]["health"] = 10
    after, events = advance(w, c, script)
    assert advance(w, c, Recorded(events)) == (after, events)
    assert after.atlas["disputes"] == []
    if action == "yield_claim":
        assert not after.atlas["deaths"] and not after.atlas["generations"]["conflicts"]
    else:
        conflict = after.atlas["generations"]["conflicts"][0]
        assert conflict["fatal"] and after.atlas["deaths"] == {conflict["loser"]: 5}
        assert [e["actor"] for e in events if e["trigger"] == "conflict"] == [
            conflict["loser"]
        ]
        assert after.agents[conflict["loser"]].location == "deceased"


def test_two_centuries_pair_matches_founder_slots(config):
    from genesis.gateway import study_prompt
    from genesis.generations import EXTENDED

    short = config("006D")
    request = studies.Study(template="006E", islands=["one", "two"], inhabitants=2)
    long = studies.compile_study(request, server.BASE)[0][0]
    assert long.study == EXTENDED
    assert long.duration_hours == 800 and long.max_decisions == 120000
    before, after = island(short), island(long)
    assert after == island(long)
    after.atlas.pop("dialogue")
    for k in before.agents:
        after.agents[k].name = before.agents[k].name
    assert before == after
    assert study_prompt("English", short.study) != study_prompt("English", long.study)
    db = History(d=short, e=long)
    for first, second in [("e", "d"), ("d", "e")]:
        result = matched(db, first, second, 5)
        assert result["extended_pair"]
        people = [p for row in result["transitions"] for p in row["people"]]
        assert sum(p["delta"]["reply_turns"] for p in people) == (
            1 if second == "e" else -1
        )
        assert all(p["delta"]["messages"] == 0 for p in people)
    with pytest.raises(ValueError, match="168 or earlier"):
        matched(db, "d", "e", 169)
    for field, value in [
        ("max_decisions", 119999),
        ("decision_interval", 3),
        ("model_digests", {"one": "new", "two": "pin"}),
    ]:
        db.configs["e"] = long.model_copy(update={field: value})
        with pytest.raises(ValueError):
            matched(db, "d", "e", 5)
    with pytest.raises(ValueError, match="800 hours"):
        studies.Study(template="006E", duration_hours=168)


def test_saved_006e_request_preserves_006d_model_pins():
    from pathlib import Path

    folder = Path(__file__).resolve().parents[1] / "experiments" / "studies"
    a, b = [
        studies.Study.model_validate_json((folder / f"{key}.json").read_text())
        for key in ("006D", "006E")
    ]
    assert a.model_copy(update={"duration_hours": 800, "template": "006E"}) == b
    assert len(b.reviewed_versions) == 5 and b.inhabitants == 20


def test_006e_boat_designs_and_crossing(config):
    from genesis.engine import available
    from genesis.replay import Recorded
    from genesis.world import World

    actors = {"a034": "coastal exploration", "a035": "test"}
    plan = {}
    for key, target in actors.items():
        plan[1, key] = {
            "action": "design",
            "title": "Water Transport Design",
            "target": target,
            "message": "Test a raft",
        }
        plan[5, key] = {"action": "gather", "resource": "wood"}
        plan[13, key] = plan[17, key] = {"action": "test", "target": key + "-1"}
        plan[21, key] = {"action": "produce", "target": key + "-1"}
        plan[25, key] = {"action": "travel", "target": "east"}
    short = studies.compile_study(
        studies.Study(template="006D", duration_hours=168), server.BASE
    )[0][0]
    initial = island(short)
    old, events = advance(initial, short, FamilyScript(short, plan))
    assert all(p["stage"] == "unsupported" for p in old.atlas["projects"].values())
    assert "design_targets" not in events[0]["observation"]["local"]
    long = studies.compile_study(studies.Study(template="006E"), server.BASE)[0][0]
    world = island(long)
    assert len({p.name for p in world.agents.values()}) == 100
    assert world.atlas["origins"] == initial.atlas["origins"]
    for hour in range(1, 34):
        before = world
        world, events = advance(before, long, FamilyScript(long, plan))
        if hour in {1, 25, 33}:
            assert advance(
                World.model_validate_json(before.model_dump_json()),
                long,
                Recorded(events),
            ) == (world, events)
        for e in events:
            key = e["actor"]
            if key not in actors or e["source"] != "model":
                continue
            assert e["outcome"] == "accepted"
            if hour == 1:
                assert e["requested_target"] == actors[key]
                assert e["proposal"]["target"] == "water transport"
                assert e["stage"] == "proposed"
                local = e["observation"]["local"]
                assert local["boat"]["food_and_water_each"] == 1
                assert local["boat"]["testing_effort"] == 2
                variants = available(e["observation"])["anyOf"]
                targets = next(
                    v["properties"]["target"]["enum"]
                    for v in variants
                    if v["properties"]["action"]["enum"] == ["design"]
                )
                assert (
                    targets
                    == local["design_targets"]
                    == sorted(long.geography.capabilities)
                )
                assert "travel" not in e["observation"]["actions"]
            if hour == 17:
                assert e["stage"] == "validated"
            if hour == 21:
                assert e["artifact"] == "water transport"
                assert world.agents[key].inventory["wood"] == 0
            if hour == 25:
                assert world.atlas["passages"][key]["arrival"] == 33
                assert all(
                    e["observation"]["self"]["inventory"][item]
                    - world.agents[key].inventory[item]
                    == 1
                    for item in ("food", "water")
                )
    assert all(
        world.agents[key].location == world.atlas["homes"]["D"] for key in actors
    )
    assert world.atlas["contacts"]["B-D"]["hour"] == 33


def test_006e_registry_is_authoritative(config):
    from genesis.archipelago import design_target

    allowed = ["water transport", "navigation", "custom skill"]
    assert (
        design_target("site", "Coastal Exploration and Water Transport", allowed)
        == "water transport"
    )
    assert (
        design_target("test", "Improved Water Transport Design", allowed)
        == "water transport"
    )
    assert design_target("navigation", "Boat", allowed) == "navigation"
    assert design_target("test", "Water storage", allowed) == "test"
    assert design_target("test", "Boat", ["test"]) == "test"
    assert design_target("raft", "Boat", ["storage"]) == "raft"
    assert design_target("custom_skill", "Craft", allowed) == "custom skill"
    assert design_target("water-transport", "Craft", allowed) == "water transport"
    c = studies.compile_study(
        studies.Study(
            template="006E",
            islands=["one", "two"],
            inhabitants=2,
            geography={"growth": True, "aging_days": 1, "capabilities": {"storage": 3}},
        ),
        server.BASE,
    )[0][0]
    w, events = advance(
        island(c),
        c,
        FamilyScript(
            c,
            {
                (1, "a001"): {
                    "action": "design",
                    "title": "Boat",
                    "target": "raft",
                    "message": "test",
                }
            },
        ),
    )
    event = next(e for e in events if e["actor"] == "a001")
    assert event["outcome"] == "unavailable"
    assert "boat" not in event["observation"]["local"]
    assert not w.atlas["projects"]


def test_group_and_private_answers_replay(config):
    from genesis.replay import Recorded
    from genesis.world import World

    c = config("006E", 4)
    w = island(c)
    a, b, d, outsider = sorted(w.agents)[:4]
    script = FamilyScript(
        c,
        {
            (1, a): {
                "action": "say",
                "target": b,
                "audience": [d],
                "message": "Can we share a boat?",
                "intent": "question",
            },
            (2, b): {
                "action": "say",
                "target": d,
                "audience": [a],
                "message": "I can build it",
                "intent": "promise",
            },
            (2, d): {
                "action": "say",
                "target": a,
                "message": "Food for wood?",
                "intent": "propose",
            },
            (3, a): {
                "action": "say",
                "target": d,
                "message": "Water for wood instead?",
                "intent": "counter",
                "also": [
                    {"target": b, "message": "Meet at the shore", "intent": "propose"}
                ],
            },
            (4, d): {
                "action": "say",
                "target": a,
                "message": "Deal",
                "intent": "accept",
            },
        },
    )
    for hour in range(1, 6):
        prev = w
        w, events = advance(w, c, script)
        saved = json.loads(json.dumps(events, sort_keys=True))
        assert advance(
            World.model_validate(
                json.loads(json.dumps(prev.model_dump(mode="json"), sort_keys=True))
            ),
            c,
            Recorded(saved),
        ) == (w, events)
        obs = {e["actor"]: e["observation"] for e in events if e["source"] == "model"}
        if hour == 2:
            assert set(obs) == {b, d}
            assert obs[b]["reply_to"] == [a, d]
            assert len(obs[b]["discussion"]["recent"]) == 1
        if hour == 3:
            assert obs[a]["reply_to"] == [b, d]
            assert [e["proposal"]["target"] for e in events if e["actor"] == a] == [
                d,
                b,
            ]
        if hour == 4:
            assert set(obs) == {b, d}
            assert "Water for wood" not in str(obs[b])
            assert obs[d]["discussion"]["recent"][-1]["terms"] == "Food for wood?"
        if hour == 5:
            assert "reply_to" not in obs[a]
            assert (
                obs[a]["discussion"]["recent"][-1]["terms"] == "Water for wood instead?"
            )
            assert not obs[outsider]["discussion"]["recent"]
            assert not w.agents[a].offers and not w.agents[a].pacts
            assert len(w.atlas["dialogue"][b]["recent"]) == 3


def test_dialogue_rejects_invalid_listeners_and_allows_silence(config):
    c = config("006E", 3)
    a, b, d, remote = sorted(island(c).agents)[:4]
    for listeners in [[a], [b], [remote], [d, d], [d, remote, a]]:
        w, events = advance(
            island(c),
            c,
            FamilyScript(
                c,
                {
                    (1, a): {
                        "action": "say",
                        "target": b,
                        "message": "Anyone?",
                        "audience": listeners,
                    }
                },
            ),
        )
        assert next(e for e in events if e["actor"] == a)["outcome"] != "accepted"
        assert not any(m["recent"] for m in w.atlas["dialogue"].values())
    script = FamilyScript(
        c,
        {
            (1, a): {
                "action": "rest",
                "speech": {"target": b, "message": "I'll help", "intent": "promise"},
            }
        },
    )
    w, _ = advance(island(c), c, script)
    w, events = advance(w, c, script)
    assert w.atlas["dialogue"][b]["topics"][0]["intent"] == "promise"
    assert [e["proposal"]["action"] for e in events] == ["rest"]
    assert advance(w, c, script)[1] == []


def test_006e_recalls_older_promises_after_small_talk(config):
    from genesis import dialogue
    from genesis.world import perceive

    w = island(config("006E", 3))
    for tick in range(1, 22):
        w.tick = tick
        dialogue.record(
            w,
            {
                "actor": "a001",
                "intent": {1: "promise", 2: "disagree"}.get(tick, "chat"),
                "proposal": {"target": "a002", "message": str(tick)},
            },
        )
    assert len(w.atlas["dialogue"]["a001"]["recent"]) == 12
    for who in ["a001", "a002"]:
        earlier = perceive(w, who, 2)["discussion"]["earlier"]
        assert [n["intent"] for n in earlier] == ["promise", "disagree"]
    assert not perceive(w, "a003", 2)["discussion"]["earlier"]


def test_006f_matched_founders_and_clock(config):
    from pathlib import Path

    from genesis import agency

    folder = Path(__file__).resolve().parents[1] / "experiments" / "studies"
    e, f = [
        studies.Study.model_validate_json((folder / f"{key}.json").read_text())
        for key in ("006E", "006F")
    ]
    assert (
        e.model_copy(
            update={
                "duration_hours": 24000,
                "template": "006F",
                "geography": e.geography.model_copy(update={"aging_days": 5}),
            }
        )
        == f
    )
    c = config("006F")
    db = History(e=config("006E"), f=c)
    for x, y in (("e", "f"), ("f", "e")):
        assert matched(db, x, y, 5)["agency_pair"]
    with pytest.raises(ValueError, match="800 or earlier"):
        matched(db, "e", "f", 801)
    db.configs["f"] = c.model_copy(
        update={"model_digests": {"one": "changed", "two": "pin"}}
    )
    with pytest.raises(ValueError):
        matched(db, "e", "f", 5)
    w = island(c)
    assert c.duration_hours == 200 * agency.YEAR
    start = w.agents["a001"].age
    assert all(not p.goal and not p.ambition for p in w.agents.values())
    life = w.atlas["agency"]
    assert life["a001"]["motives"] != life["a002"]["motives"]
    for p in w.agents.values():
        p.inventory.update(food=25, water=25)
    for _ in range(120):
        w, _ = advance(w, c, FamilyScript(c, {}))
    assert w.agents["a001"].age == start + 1
    assert w.agents["a001"].turns == 30


def test_006f_risk_and_personal_goals(config):
    from genesis.replay import Recorded
    from genesis.world import World, perceive

    c = config("006F")
    w = island(c)
    k = "a001"
    p = w.agents[k]
    p.inventory["water"] = 0
    p.needs["water"] = 100
    p.routine = "wood"
    assert perceive(w, k)["personal"]["immediate"]["hours_to_death_if_unchanged"] == 25
    script = FamilyScript(
        c,
        {
            (hour, k): {"action": "rest", "goal": text}
            for hour, text in [(1, "Study tides"), (5, "Seek shade"), (9, "none")]
        },
    )
    for hour in range(1, 10):
        old = World.model_validate(
            json.loads(json.dumps(w.model_dump(mode="json"), sort_keys=True))
        )
        w, events = advance(w, c, script)
        assert advance(old, c, Recorded(events)) == (w, events)
        if hour == 1:
            assert w.agents[k].goal == "Study tides"
            assert k in perceive(w, "a002")["personal"]["visible_distress"]
            assert k not in perceive(w, "a003")["personal"]["visible_distress"]
    state = w.atlas["agency"][k]
    assert [g["goal"] for g in state["goals"]] == ["Study tides", "Seek shade", ""]
    assert not w.agents[k].goal
    assert state["memories"][0]["danger"]["water"] == 100
    assert w.atlas["survival"]["people"][k]["health"] < 100


def test_006f_local_learning_and_loss(config):
    from genesis import agency, archipelago

    c = config("006F")
    w = island(c)
    for k in ("a001", "a002"):
        w.agents[k].inventory.update(food=25, water=25)
        w.agents[k].age = 20
    script = FamilyScript(
        c,
        {
            (1, "a001"): {
                "action": "invite",
                "pact": "family",
                "title": "Home",
                "target": "a002",
            },
            (5, "a002"): {"action": "agree", "target": "a001"},
            (9, "a001"): {"action": "parent", "target": "a002", "goal": "Collect wood"},
            (13, "a001"): {"action": "gather", "resource": "wood"},
        },
    )
    for _ in range(9):
        w, _ = advance(w, c, script)
    w.atlas["methods"]["a001"] = ["water transport"]
    for _ in range(5):
        w, _ = advance(w, c, script)
    child = "a005"
    assert not w.agents[child].goal
    assert "water transport" in w.atlas["methods"][child]
    assert {"from": "a001", "practice": "gather wood"} in w.atlas["agency"][child][
        "teachings"
    ]
    archipelago.death(w, "a001", "dehydration")
    life = w.atlas["agency"]
    assert life[child]["grief"] >= 55
    assert life["a002"]["losses"] == ["a001"]
    assert not life["a003"]["losses"]
    w.agents["a003"].location = w.agents["a002"].location
    agency.clock(w)
    assert life["a003"]["losses"] == ["a001"]
    assert (
        agency.classify("Build a canoe", "agriculture", ["water transport"])
        == "water transport"
    )
    assert (
        agency.classify("Canoe storage", "preservation", ["water transport"])
        == "preservation"
    )


def test_006f_stops_only_after_last_death(config):
    from genesis.archipelago import death
    from genesis.engine import exhausted

    c = config("006F")
    w = island(c)
    for k in w.agents:
        assert not exhausted(w, c)
        death(w, k, "starvation")
    assert exhausted(w, c)
    assert w.atlas["extinct"]


def test_006f_writing_milestones_and_replay(config):
    from genesis.replay import Recorded
    from genesis.world import World

    c = config("006F", n=3)
    w = island(c)
    for p in w.agents.values():
        p.inventory.update(food=25, water=25, wood=2)
    key = "m1-a001"
    plan = {
        (1, "a001"): {
            "action": "mark_wood",
            "title": "Paths",
            "message": "△ ↑",
            "goal": "Navigate",
        },
        (1, "a002"): {"action": "read_mark", "target": key},
        (1, "a003"): {"action": "gather", "resource": "wood"},
        (5, "a001"): {
            "action": "explain_mark",
            "target": key,
            "message": "△ means climb",
        },
        (5, "a002"): {"action": "attach_mark", "target": key, "message": "↘ lake"},
        (5, "a003"): {
            "action": "record_event",
            "target": "h1",
            "title": "Past",
            "message": "I cut wood",
        },
        (9, "a003"): {"action": "study_mark", "target": key},
        (9, "a001"): {"action": "sign_mark", "target": key},
        (13, "a003"): {"action": "sign_mark", "target": key},
        (33, "a002"): {"action": "study_mark", "target": key},
    }
    for hour in range(1, 34):
        prev = World.model_validate(
            json.loads(json.dumps(w.model_dump(mode="json"), sort_keys=True))
        )
        w, events = advance(w, c, FamilyScript(c, plan))
        assert advance(prev, c, Recorded(events)) == (w, events)
        d = w.atlas["writing"]
        if hour == 1:
            assert w.agents["a001"].inventory["wood"] == 1
            assert not d["items"][key]["readers"]
            assert (
                next(e for e in events if e["actor"] == "a002")["outcome"]
                == "unavailable"
            )
        if hour == 5:
            obs = {e["actor"]: e["observation"] for e in events if "observation" in e}
            assert key in obs["a002"]["writing"]["marks"]
            assert "△ ↑" not in json.dumps(obs["a002"], ensure_ascii=False)
            assert key not in obs["a004"]["writing"]["marks"]
            assert d["items"]["m5-a003"]["reference"] == {"hour": 1, "action": "gather"}
            assert "public" not in d["first"]["A"]
        if hour == 13:
            obs = next(e["observation"] for e in events if e["actor"] == "a003")
            assert obs["writing"]["remembered"][0]["key"] == "△ means climb"
            assert not w.agents["a003"].pacts
        if hour < 33:
            assert "education" not in d["first"]["A"]
    assert {k: m["hour"] for k, m in d["first"]["A"].items()} == {
        "writing": 1,
        "public": 9,
        "history": 5,
        "agreement": 13,
        "education": 33,
    }
    assert "B" not in d["first"]


def test_006f_physical_marks_and_legacy_isolation(config):
    from genesis import archipelago, writing
    from genesis.engine import WritingProposal, available, prepare_turn

    c = config("006F")
    w = island(c)
    a, b, visitor = "a001", "a002", "a003"
    w.tick = 1
    w.agents[a].inventory["wood"] = 1
    make = WritingProposal(
        action="mark_wood", title="Trail", message="◇", summary="Mark"
    )
    old = config("006E")
    baseline = island(old)
    assert apply(baseline, a, make) == "disabled"
    ctx = prepare_turn(baseline, old, a)
    assert "writing" not in ctx
    assert all(
        v["properties"]["action"]["enum"][0] not in writing.ARGS
        for v in available(ctx)["anyOf"]
    )
    assert apply(w, a, make) == "accepted"
    w.tick = 5
    assert apply(w, a, make) == "needs_wood"
    key = "m1-a001"

    def do(k, verb, target=key):
        return apply(w, k, WritingProposal(action=verb, target=target, summary="Try"))

    assert do(b, "sign_mark") == "cannot_sign"
    assert do(visitor, "read_mark") == "mark_unavailable"
    assert do(a, "carry_mark") == "accepted"
    assert do(b, "read_mark") == "mark_unavailable"
    w.agents[a].location = w.agents[visitor].location
    assert key not in writing.view(w, visitor)["marks"]
    assert do(a, "leave_mark") == "accepted"
    assert do(visitor, "read_mark") == "accepted"
    assert do(visitor, "carry_mark") == "accepted"
    archipelago.death(w, visitor, "starvation")
    assert key in writing.view(w, "a004")["marks"]
    assert do("a004", "read_mark") == "accepted"
    assert do(b, "read_mark") == "mark_unavailable"
    mountain = next(iter(w.atlas["minerals"]))
    w.agents[b].location = mountain
    stock = w.atlas["minerals"][mountain]
    assert apply(w, b, make.model_copy(update={"action": "carve_stone"})) == "accepted"
    assert w.atlas["minerals"][mountain] == stock - 1
    w.tick = 9
    assert do(b, "carry_mark", "m5-a002") == "not_portable"


def test_006g_matched_ecosystem_and_replay(config):
    from pathlib import Path

    from genesis import ecology
    from genesis.engine import available, prepare_turn
    from genesis.replay import Recorded
    from genesis.world import World

    folder = Path(__file__).resolve().parents[1] / "experiments" / "studies"
    f, g = [
        studies.Study.model_validate_json((folder / f"{key}.json").read_text())
        for key in ("006F", "006G")
    ]
    assert f.model_copy(update={"template": "006G"}) == g
    base, c = config("006F"), config("006G")
    db = History(f=base, g=c)
    assert matched(db, "f", "g", 5)["ecology_pair"]
    assert matched(db, "g", "f", 5)["ecology_pair"]
    db.rows["g"][0][1]["atlas"]["ecology"]["regions"]["A"]["fertility"] = 999
    with pytest.raises(ValueError):
        matched(db, "g", "f", 5)
    old, w = island(base), island(c)
    assert old.agents == w.agents
    assert "ecology" not in old.atlas
    ctx = prepare_turn(old, base, "a001")
    assert all(
        v["properties"]["action"]["enum"][0] not in ecology.ARGS
        for v in available(ctx)["anyOf"]
    )
    d = w.atlas["ecology"]
    assert d["regions"]["A"]["fertility"] > d["regions"]["B"]["fertility"]
    assert d["regions"]["A"]["initial"]["fish"] < d["regions"]["B"]["initial"]["fish"]
    for p in w.agents.values():
        p.inventory.update(food=25, water=25)
    plan = FamilyScript(
        c,
        {
            (1, "a001"): {"action": "fish", "target": "fish", "goal": "Eat"},
            (1, "a002"): {"action": "collect", "target": "sand"},
            (5, "a002"): {"action": "list_trade", "title": "sand", "target": "food"},
            (9, "a001"): {"action": "take_trade", "target": "a002"},
        },
    )
    for h in range(1, 121):
        prev = w
        w, events = advance(w, c, plan)
        if h in (1, 5, 9, 24, 48, 120):
            start = World.model_validate(
                json.loads(json.dumps(prev.model_dump(mode="json"), sort_keys=True))
            )
            assert advance(start, c, Recorded(events)) == (w, events)
        if h == 1:
            obs = next(e for e in events if e["actor"] == "a001")
            assert obs["harvest"] >= 1
            assert "regions" not in obs["observation"]["ecology"]
            assert "boar" not in obs["observation"]["ecology"]["local"]
        if h == 9:
            assert ecology.bag(w, "a001")["sand"] == 1
            assert "sand" not in ecology.bag(w, "a002")
            assert w.atlas["ecology"]["regions"]["A"]["totals"]["trades"] == 1
    assert len(w.atlas["ecology"]["history"]) == 6
    assert w.atlas["ecology"]["season"] == "winter"
    assert ecology.season(121) == "spring"


def test_006g_harvest_loss_and_migration(config):
    from genesis import ecology
    from genesis.engine import EcologyProposal

    w = island(config("006G"))
    a = w.atlas
    d = a["ecology"]
    k = "a001"
    p = w.agents[k]
    tag = p.location.split("_")[-1]
    river = "river_" + tag
    forest = "forest_" + tag
    d["sites"][river]["stock"]["fish"] = 0
    w.sites[forest].stock["wood"] = 0
    w.tick = 24
    ecology.environment(w)
    assert d["sites"][river]["stock"]["fish"] == 1
    assert d["sites"][forest]["stock"]["deer"] == 0
    assert d["regions"]["A"]["totals"]["migrations"] > 0
    fish = EcologyProposal(action="fish", target="fish", summary="Catch")
    for l in d["sites"]:
        if d["zones"][l] == "A" and "fish" in d["sites"][l]["stock"]:
            p.location = l
            while d["sites"][l]["stock"]["fish"]:
                assert apply(w, k, fish) == "accepted"
            assert apply(w, k, fish) == "unavailable"
    ecology.snapshot(w)
    assert d["regions"]["A"]["losses"]["fish"] == 24
    p.inventory["food"] = 6
    a["artifacts"]["a002"] = ["preservation"]
    w.agents["a002"].inventory["food"] = 6
    w.tick = 48
    ecology.environment(w)
    assert p.inventory["food"] == 3 and w.agents["a002"].inventory["food"] == 6
    assert ecology.populations(d, "A")["fish"] == 0
    assert ecology.populations(d, "B")["fish"] > 0


def test_006g_farming_domestication_and_crafting(config):
    from genesis import ecology
    from genesis.engine import EcologyProposal

    w = island(config("006G"))
    k = "a001"
    p = w.agents[k]
    tag = p.location.split("_")[-1]
    p.location = "fields_" + tag
    p.inventory.update(food=5, water=5)
    d = w.atlas["ecology"]
    s = d["sites"][p.location]

    def do(action, target):
        return apply(w, k, EcologyProposal(action=action, target=target, summary="Try"))

    w.tick = 1
    assert do("plant", "grain") == "accepted"
    assert do("reap", "grain") == "unavailable"
    assert do("tame", "sheep") == do("tame", "sheep") == "accepted"
    assert do("tend", "sheep") == "unavailable"
    w.tick = 24
    ecology.environment(w)
    assert s["herds"]["sheep"]["size"] == 3
    assert do("tend", "sheep") == "accepted"
    assert ecology.bag(w, k)["wool"] == 3
    v = w.atlas["survival"]["people"][k]
    v["exposure"] = 90
    assert do("make", "warm layer") == "accepted"
    assert v["exposure"] == 60
    assert do("reap", "grain") == "accepted"
    assert do("reap", "grain") == "unavailable"
    w.tick = 91
    assert do("plant", "vegetables") == "unavailable"
    assert p.inventory["water"] == 3
    p.location = "mountain_" + tag
    for item in ("iron", "coal"):
        assert do("collect", item) == "accepted"
    assert do("make", "iron tools") == "accepted"
    assert "iron" not in ecology.bag(w, k)
    assert do("collect", "copper") == "accepted"
    assert ecology.bag(w, k)["copper"] == 2


def test_006g_boars_warn_and_do_not_kill(config):
    from genesis import ecology
    from genesis.engine import EcologyProposal

    w = island(config("006G"))
    k = "a001"
    p = w.agents[k]
    p.location = "forest_" + p.location.split("_")[-1]
    assert "danger" in ecology.view(w, k)
    v = w.atlas["survival"]["people"][k]
    hunt = EcologyProposal(action="hunt", target="boar", summary="Hunt")
    w.tick = 1
    assert apply(w, k, hunt) == "accepted" and v["health"] == 100
    stock = w.atlas["ecology"]["sites"][p.location]["stock"]
    v["health"] = 5
    for h in range(25, 500, 4):
        w.tick = h
        stock["boar"] = 2
        event = {}
        if apply(w, k, hunt, audit=event) == "escaped_boar":
            assert event["injury"] == 4 and v["health"] == 1
            assert stock["boar"] == 2
            break
    else:
        pytest.fail("Expected a boar encounter")


@pytest.mark.parametrize("template", ["006F", "006G"])
def test_goal_after_failed_first_action(config, template):
    from genesis.replay import Recorded
    from genesis.world import World

    c = config(template)
    w = island(c)
    k = "a001"
    goal = "Build shelter before the next storm"
    w.agents[k].inventory["wood"] = 0
    site = w.sites[w.agents["a003"].location]
    site.stock["wood"] = 1
    script = FamilyScript(
        c,
        {
            (1, k): {"action": "settle", "goal": goal},
            (1, "a002"): {"action": "say", "target": k, "message": "Hello"},
            (2, k): {"action": "rest", "goal": "Change goal on reply"},
            (1, "a003"): {
                "action": "gather",
                "resource": "wood",
                "goal": "Build a boat",
            },
            (1, "a004"): {
                "action": "gather",
                "resource": "wood",
                "goal": "Start a fire",
            },
            (5, k): {"action": "settle"},
            (9, k): {"action": "settle", "goal": "Collect timber"},
            (13, k): {"action": "settle", "goal": "none"},
            (17, k): {"action": "gather", "goal": "Invalid missing resource"},
        },
    )
    expected = goal if template == "006G" else ""
    for hour in range(1, 18):
        before = World.model_validate_json(w.model_dump_json())
        w, events = advance(w, c, script)
        assert advance(before, c, Recorded(events)) == (w, events)
        e = next((event for event in events if event["actor"] == k), None)
        if hour == 1:
            assert e["outcome"] == "needs_wood"
            assert e.get("goal_change", "") == expected
            assert not w.atlas["survival"]["shelters"]
            failed = next(
                event for event in events if event["outcome"] == "unavailable"
            )
            assert w.agents[failed["actor"]].goal == (
                failed["proposal"]["goal"] if template == "006G" else ""
            )
        if hour == 2:
            assert e["trigger"] == "reply"
        if hour == 5:
            assert e["observation"]["self"]["goal"] == expected
            assert e["observation"]["priority"]["goal"] == expected
        if hour < 9:
            assert w.agents[k].goal == expected
        if hour == 9 and template == "006G":
            assert w.agents[k].goal == "Collect timber"
        if hour == 17:
            assert e["outcome"] == "invalid_proposal"
    assert not w.agents[k].goal
    assert w.atlas["agency"][k]["goals"] == (
        [
            {"hour": 1, "goal": goal},
            {"hour": 9, "goal": "Collect timber"},
            {"hour": 13, "goal": ""},
        ]
        if template == "006G"
        else []
    )


def test_006h_mixed_island_and_matched_comparison(config):
    from collections import Counter
    from pathlib import Path

    from genesis.gateway import study_prompt

    from .registry import GEMMA, GRANITE, REGISTRY

    folder = Path(__file__).resolve().parents[1] / "experiments" / "studies"
    requests = [
        studies.Study.model_validate_json((folder / f"{key}.json").read_text())
        for key in ("006G", "006H")
    ]
    left, right = requests
    assert (
        left.model_copy(
            update={
                "template": "006H",
                "reviewed_versions": {
                    **left.reviewed_versions,
                    GRANITE: REGISTRY[GRANITE]["version"],
                },
            }
        )
        == right
    )
    g, h = [
        studies.compile_study(
            req.model_copy(update={"reviewed_versions": None}), server.BASE
        )[0][0]
        for req in requests
    ]
    assert studies.allocations(studies.Study(template="006H")) == [h.assignments]
    assert studies.allocations(studies.Study(template="006H", assignment_seed=63)) != [
        h.assignments
    ]
    assert "resource_choices" not in study_prompt(g.language, g.study)
    assert "resource_choices" in study_prompt(h.language, h.study)
    before, after = island(g), island(h)
    assert after.atlas.pop("founder_models") == h.assignments
    assert before == after
    assert Counter(h.origins.values()) == dict.fromkeys("ABCDE", 20)
    changed = {k for k in h.assignments if g.model_for(k) != h.model_for(k)}
    assert len(changed) == 10
    assert all(
        h.origins[k] == "E" and h.model_for(k) == GRANITE and g.model_for(k) == GEMMA
        for k in changed
    )
    assert Counter(h.assignments.values()) == studies.TEMPLATES["006H"][1]
    assert len(h.model_digests) == 6
    for override in ({"inhabitants": 10}, {"islands": [*studies.GEMMA_STUDY, GRANITE]}):
        with pytest.raises(ValueError, match="five original"):
            studies.Study(template="006H", **override)
    db = History(g=g, h=h)
    for first, second in (("g", "h"), ("h", "g")):
        comparison = matched(db, first, second, 5)
        assert comparison["mixed_pair"]
        assert (
            sum(t["n"] for t in comparison["transitions"] if t["from"] != t["to"]) == 10
        )
    db.configs["h"] = h.model_copy(
        update={"model_digests": {**h.model_digests, GEMMA: "changed"}}
    )
    with pytest.raises(ValueError):
        matched(db, "g", "h", 5)


def test_006h_cross_model_replies_goals_and_descendants(config):
    from genesis.replay import Recorded

    from .registry import GEMMA, GRANITE

    h = studies.compile_study(studies.Study(template="006H"), server.BASE)[0][0]
    w = island(h)
    parent = next(k for k, m in h.assignments.items() if m == GRANITE)
    peer = next(k for k, m in h.assignments.items() if m == GEMMA)
    for k in (parent, peer):
        w.agents[k].age = 20
        w.agents[k].inventory["wood"] = 0
    script = FamilyScript(
        h,
        {
            (1, parent): {"action": "say", "target": peer, "message": "Share a home?"},
            (2, peer): {"action": "say", "target": parent, "message": "Yes"},
            (5, parent): {"action": "settle", "goal": "Make a home"},
        },
    )
    for _ in range(5):
        prev = w
        w, events = advance(w, h, script)
        assert advance(prev, h, Recorded(events)) == (w, events)
        if w.tick == 2:
            assert any(
                e["actor"] == peer
                and e["trigger"] == "reply"
                and e["outcome"] == "accepted"
                and e["model"] == GEMMA
                for e in events
            )
    assert w.agents[parent].goal == "Make a home"
    for k, other in ((parent, peer), (peer, parent)):
        w.agents[k].pacts[other] = {"family": "Home"}
    for k, other in ((parent, peer), (peer, parent)):
        family = w.model_copy(deep=True)
        assert (
            apply(family, k, Proposal(action="parent", target=other, summary="Family"))
            == "accepted"
        )
        child = next(iter(family.atlas["births"]))
        assert family.atlas["origins"][child] == "E"
        assert h.model_for(child) == h.model_for(k)


def test_006h_sand_review_before_speech_and_replay(config, monkeypatch):
    from genesis.__main__ import LocalModels
    from genesis.engine import prepare_turn
    from genesis.replay import Recorded

    h = studies.compile_study(studies.Study(template="006H"), server.BASE)[0][0]
    w = island(h)
    finn, val = "a062", "a061"
    beach = w.agents[finn].location
    fields = "fields_" + beach.split("_")[1]
    w.sites[beach].stock.update(food=0, wood=0)
    calls = {}

    def decide(model, ctx, schema):
        k = ctx["id"]
        calls[k] = calls.get(k, 0) + 1
        options = ctx["resource_choices"]["options"]
        p = {"action": "rest", "summary": "Rest", "goal": "Recover"}
        if k in (finn, val):
            assert "gather.resource" not in options
            assert "water" in ctx["resource_choices"]["no_local_gather_source"]
            assert set(ctx["resource_choices"]["depleted_here"]) == {"food", "wood"}
            assert "food" in options["move.target"][fields]
            assert list(options["collect.target"]) == ["sand"]
            assert "fish" in options["fish.target"]
            assert "bird" in options["hunt.target"]
            p = {
                "action": "collect",
                "target": "sand",
                "goal": "Find food",
                "summary": "Gathering food and water to meet immediate needs.",
            }
            if k == finn:
                if "reconsider_choice" in ctx:
                    assert "sand" in ctx["reconsider_choice"]["reason"]
                    p = {
                        "action": "move",
                        "target": fields,
                        "goal": "Find food",
                        "summary": "Move to the fields for food",
                    }
                else:
                    p["summary"] = (
                        "Finn is going to the fields to gather food and water."
                    )
                    p["speech"] = {"target": val, "message": "Discarded draft"}
        elif k == "a063":
            p = {
                "action": "collect",
                "target": "sand",
                "summary": "Collect sand to make glass",
                "goal": "Find water",
            }
        return json.dumps(p), {
            "input_tokens": 17,
            "output_tokens": 10,
            "attempts": 1,
            "latency_ms": 5,
        }

    monkeypatch.setattr("genesis.__main__.Ollama.decide", decide)
    # Keep the native request adapter. No real inference, memory checks or disk writes.
    models = LocalModels(h)
    monkeypatch.setattr(
        models.scheduler, "batch", lambda requests, fn: [fn(*r) for r in requests]
    )
    result, events = advance(w, h, models)
    assert len(calls) == 100 and sum(calls.values()) == 102
    assert calls[finn] == calls[val] == 2
    assert result.agents[finn].location == fields
    assert finn not in result.atlas["ecology"]["bags"]
    assert result.atlas["ecology"]["bags"][val]["sand"] == 1
    assert result.atlas["ecology"]["bags"]["a063"]["sand"] == 1
    assert not any(e.get("trigger") == "alongside" for e in events)
    by_actor = {e["actor"]: e for e in events}
    assert "choice_warning" in by_actor[val]
    assert "choice_warning" not in by_actor[finn]
    assert (
        by_actor[finn]["observation"]["reconsider_choice"]["choice"] == "collect sand"
    )
    assert by_actor[finn]["budget_tokens"] == 54
    assert by_actor[finn]["usage"]["attempts"] == 2
    assert advance(w, h, Recorded(events)) == (result, events)
    result.tick = 5
    ctx = prepare_turn(result, h, val)
    assert ctx["resource_choices"]["recent_results"][0]["received"] == {"sand": 1}
    assert not prepare_turn(result, h, "a063")["resource_choices"]["recent_results"]
    assert "resource_choices" not in prepare_turn(
        island(config("006G")), config("006G"), "a001"
    )


@pytest.mark.parametrize(
    ("verb", "target", "summary", "warn"),
    [
        ("collect", "sand", "Collect sand for trading for food", False),
        ("collect", "sand", "Gather up to three units of food and water.", True),
        ("collect", "sand", "I’ll collect shellfish from the shoreline", True),
        ("collect", "berries", "Gather food", False),
        ("fish", "fish", "Catch fish for food", False),
        ("hunt", "bird", "Hunt a bird for food", False),
        ("move", "fields_3720", "Move to the fields to gather food", False),
        ("move", "fields_3720", "Move to the forest", True),
        ("move", "fields_3720", "Gather food in the fields", True),
    ],
)
def test_006h_contradictions(verb, target, summary, warn):
    from genesis.choice_review import conflict
    from genesis.engine import EcologyProposal

    p = EcologyProposal(action=verb, target=target, summary=summary)
    assert bool(conflict({"self": {"location": "beach_3720"}}, p)) == warn


def learning_config():
    from pathlib import Path

    saved = Path(__file__).resolve().parents[1] / "experiments/studies/006I.json"
    req = studies.Study.model_validate_json(saved.read_text())
    return studies.compile_study(
        req.model_copy(update={"reviewed_versions": None}), server.BASE
    )[0][0]


def test_learning_preset_match_and_replay(config):
    from genesis.engine import prepare_turn
    from genesis.replay import Recorded

    h = studies.compile_study(studies.Study(template="006H"), server.BASE)[0][0]
    c = learning_config()
    assert h.assignments == c.assignments
    before, after = island(h), island(c)
    assert after.atlas.pop("learning") == {}
    assert before == after
    assert "learning" not in prepare_turn(before, h, "a001")
    db = History(h=h, i=c)
    assert matched(db, "h", "i", 5)["learning_pair"]
    w = island(c)
    result, events = advance(w, c, Script(c))
    assert advance(w, c, Recorded(events)) == (result, events)


def act_i(w, c, t, k, action, **kwargs):
    from genesis.engine import take_turn

    w.tick = t
    raw = json.dumps(dict(action=action, summary=action, **kwargs))
    return take_turn(
        w, c, k, None, result=(raw, {"input_tokens": 10, "output_tokens": 10})
    )


def test_learning_project_and_failure(config):
    from genesis.choice_review import conflict
    from genesis.engine import LearningProposal, available, prepare_turn

    c = learning_config()
    w = island(c)
    owner, helper, donor = "a001", "a002", "a003"
    for key in (owner, helper, donor):
        w.agents[key].location = w.sites[w.agents[key].location].routes[0]
    for k in (owner, helper, donor):
        w.agents[k].inventory["wood"] = 0
    w.agents[donor].inventory["wood"] = 2
    design = {"target": "water transport", "title": "Raft", "message": "Check buoyancy"}
    project = act_i(w, c, 1, owner, "design", **design)["project"]
    failed = act_i(
        w,
        c,
        5,
        helper,
        "assist",
        target=project,
        goal="Explore",
        plan="Ask for wood > test",
    )
    assert failed["outcome"] == "needs_wood"
    w.tick = 9
    ctx = prepare_turn(w, c, helper)
    info = ctx["learning"]
    assert (
        info["steps"] == ["Ask for wood", "test"] and w.agents[helper].goal == "Explore"
    )
    assert "wood" in info["visible_supplies"][donor]
    assert "a021" not in info["visible_supplies"]
    assert "needs_wood" in conflict(
        ctx, LearningProposal(action="assist", target=project, summary="Help")
    )
    assert project in conflict(
        ctx, LearningProposal(action="design", summary="Raft", **design)
    )
    assert not any(
        v["properties"]["action"]["enum"] == ["supply"] for v in available(ctx)["anyOf"]
    )
    assert act_i(w, c, 9, donor, "supply", target=project)["donated_wood"] == 1
    assert act_i(w, c, 13, donor, "supply", target=project)["outcome"] == "unavailable"
    assert w.agents[donor].inventory["wood"] == 1
    e = act_i(w, c, 17, helper, "assist", target=project)
    assert e["outcome"] == "accepted", e["outcome"]
    assert e["used_donation"] == 1 and e["test_chance"] == 0.75
    assert w.agents[helper].inventory["wood"] == 0
    assert not w.atlas["learning"][helper]["setbacks"]
    assert w.atlas["projects"][project]["effort"] == 2
    assert e["stage"] == "validated"
    assert act_i(w, c, 21, donor, "supply", target=project)["outcome"] == "accepted"
    assert (
        act_i(w, c, 25, owner, "produce", target=project)["artifact"]
        == "water transport"
    )
    assert all(w.agents[k].inventory["wood"] == 0 for k in (owner, helper, donor))
    # A learned method uses its function name without a project ID.
    w.atlas["methods"][helper] = ["water transport"]
    w.agents[helper].inventory["wood"] = 1
    copied = act_i(w, c, 29, helper, "produce", target="water transport")
    assert copied["stage"] == "replicated"
    assert copied["practice"] == {"water transport": 2}


def test_learning_practice_limits_and_promises(config):
    from genesis.engine import prepare_turn

    c = learning_config()
    w = island(c)
    k = "a001"
    loc = w.agents[k].location
    w.sites[loc].stock["wood"] = 14
    for tick, expected in zip((1, 5, 9, 13, 17), (3, 3, 3, 4, 1)):
        assert act_i(w, c, tick, k, "gather", resource="wood")["harvest"] == expected
    assert w.sites[loc].stock["wood"] == 0
    for key in (k, "a002"):
        w.agents[key].location = w.sites[loc].routes[0]
    loc = w.agents[k].location
    act_i(w, c, 21, k, "say", target="a002", message="I will help", intent="promise")
    w.agents["a002"].location = w.sites[loc].routes[0]
    w.tick = 25
    ctx = prepare_turn(w, c, k)
    assert ctx["learning"]["commitments"][0]["text"] == "I will help"
    assert "a002" not in ctx["learning"]["visible_supplies"]
    w.agents["a002"].location = loc
    act_i(w, c, 29, k, "say", target="a002", message="Done", intent="resolve")
    assert w.atlas["learning"][k]["commitments"] == []


@pytest.fixture
def scarcity_config(config):
    from pathlib import Path

    saved = Path(__file__).resolve().parents[1] / "experiments/studies/006J.json"
    req = studies.Study.model_validate_json(saved.read_text())
    return studies.compile_study(
        req.model_copy(update={"reviewed_versions": None}), server.BASE
    )[0][0]


def test_scarcity_blind_start_and_comparison(scarcity_config):
    from genesis.engine import available, prepare_turn
    from genesis.gateway import build_messages, study_prompt
    from genesis.replay import Recorded
    from genesis.scarcity import WORKS

    c = scarcity_config
    i = learning_config()
    before, w = island(i), island(c)
    assert c.assignments == i.assignments
    assert w.agents == before.agents and w.sites == before.sites
    assert w.atlas["ecology"] == before.atlas["ecology"]
    assert "scarcity" not in before.atlas
    before.tick = 1
    assert "design_targets" in prepare_turn(before, i, "a001")["local"]
    w.tick = 1
    ctx = prepare_turn(w, c, "a001")
    schema = available(ctx)
    payload = json.dumps(
        [build_messages(ctx, schema, study_prompt(c.language, c.study)), schema]
    ).lower()
    for name in [*WORKS, "boat", "design_targets", "dry provisions", "dried"]:
        assert name not in payload
    assert "enum" not in next(
        v["properties"]["target"]
        for v in schema["anyOf"]
        if v["properties"]["action"]["enum"] == ["design"]
    )
    db = History(i=i, j=c)
    assert matched(db, "i", "j", 5)["scarcity_pair"]
    initial = island(c)
    end, events = advance(initial, c, Script(c))
    assert advance(initial, c, Recorded(events)) == (end, events)


@pytest.mark.parametrize(
    ("title", "name"),
    [
        ("Catch rain water", "rain catchment"),
        ("Dig a well", "well"),
        ("Water the crops", "irrigation"),
        ("Replant trees", "forestry"),
        ("Dry fish", "preservation"),
        ("Shared storage", "storehouse"),
        ("Water wheel", "renewable power"),
        ("Cargo raft", "freight"),
    ],
)
def test_scarcity_invent_then_build(scarcity_config, title, name):
    from genesis import scarcity

    c = scarcity_config
    w = island(c)
    k = "a001"
    loc = w.agents[k].location
    s = scarcity.site(w, loc)
    w.agents[k].inventory["wood"] = 3
    e = act_i(
        w,
        c,
        1,
        k,
        "design",
        title=title,
        target="meet local needs",
        message="Measure output for a day",
    )
    project = e["project"]
    assert e["interpreted_as"] == name
    assert not s["built"]
    assert act_i(w, c, 5, k, "test", target=project)["stage"] == "proposed"
    assert act_i(w, c, 9, k, "test", target=project)["stage"] == "validated"
    assert not s["built"]
    assert act_i(w, c, 13, k, "produce", target=project)["artifact"] == name
    assert w.agents[k].inventory["wood"] == 0
    assert name in w.atlas["methods"][k]
    if name != "freight":
        assert s["built"][name] == {"hour": 13, "builder": k}
    if name == "well":
        assert act_i(w, c, 17, "a002", "use", target="draw water")["units"] == 4
        assert s["ground"] == 8
        assert (
            act_i(w, c, 21, "a021", "use", target="draw water")["outcome"]
            == "unavailable"
        )


def test_scarcity_finite_water_power_and_recovery(scarcity_config):
    from genesis import ecology, scarcity

    w = island(scarcity_config)
    k = "a001"
    loc = w.agents[k].location
    s = scarcity.site(w, loc)
    for name in ["well", "rain catchment", "renewable power"]:
        scarcity.install(w, k, name, {})
    w.atlas["survival"]["weather"][loc.split("_")[1]] = "storm"
    w.tick = 4
    scarcity.environment(w)
    assert s["water"] == 2 and s["power"] == 1
    assert scarcity.operate(w, k, "draw water", {}) == "accepted"
    assert s["ground"] == 6 and s["power"] == 0
    assert scarcity.operate(w, k, "take rain", {}) == "accepted"
    assert scarcity.operate(w, k, "take rain", {}) == "unavailable"
    s["pressure"] = 24
    w.tick = 24
    scarcity.environment(w)
    assert s["ground"] == 18 and s["damage"] == 25
    assert ecology.renew(w, loc, "food", 20) == 15
    ecology.change(w, k, "iron", 1)
    assert (
        act_i(w, scarcity_config, 25, k, "make", target="iron tools")["power_used"] == 1
    )
    assert not s["power"]
    w.tick = 48
    scarcity.environment(w)
    assert s["damage"] == 20


def test_scarcity_food_forest_and_shipments(scarcity_config):
    from genesis import ecology, scarcity

    c = scarcity_config
    w = island(c)
    k = "a001"
    p = w.agents[k]
    coast = p.location
    forest = coast.replace("beach", "forest")
    p.location = forest
    w.sites[forest].stock["wood"] = 0
    scarcity.install(w, k, "forestry", {})
    assert act_i(w, c, 1, k, "use", target="plant trees")["ready"] == 25
    assert p.inventory["water"] == 1
    w.tick = 25
    scarcity.environment(w)
    assert w.sites[forest].stock["wood"] == 6
    p.location = coast.replace("beach", "fields")
    scarcity.install(w, k, "irrigation", {})
    assert act_i(w, c, 29, k, "plant", target="grain")["outcome"] == "accepted"
    assert w.atlas["ecology"]["sites"][p.location]["plots"]["grain"]["yield"] >= 7
    assert p.inventory["water"] == 0
    p.location = coast
    for name in ["storehouse", "preservation"]:
        scarcity.install(w, k, name, {})
    p.inventory["food"] = 8
    assert act_i(w, c, 33, k, "use", target="store food")["units"] == 3
    w.tick = 48
    scarcity.environment(w)
    ecology.environment(w)
    assert p.inventory["food"] == 5
    assert act_i(w, c, 49, "a002", "use", target="take food")["units"] == 3
    assert (
        act_i(w, c, 53, "a003", "use", target="take food")["outcome"] == "unavailable"
    )
    w.atlas["artifacts"][k] = ["freight", "water transport"]
    p.inventory.update(wood=10, water=4)
    assert act_i(w, c, 57, k, "use", target="load wood")["units"] == 8
    assert p.inventory["wood"] == 2
    assert act_i(w, c, 61, k, "travel", target="east")["outcome"] == "accepted"
    trip = w.atlas["passages"][k]
    assert trip["destination"] != coast
    from genesis import archipelago

    w.tick = trip["arrival"]
    list(archipelago.clock(w))
    from genesis.engine import prepare_turn

    w.tick = 73
    ctx = prepare_turn(w, c, k)
    recipient = next(iter(ctx["peers"]))
    e = act_i(w, c, 77, k, "use", target="deliver " + recipient)
    assert e["outcome"] == "accepted" and w.agents[recipient].inventory["wood"] == 8
    assert k not in w.atlas["scarcity"]["cargo"]


@pytest.fixture
def resource_config(config):
    from pathlib import Path

    saved = Path(__file__).resolve().parents[1] / "experiments/studies/006K.json"
    req = studies.Study.model_validate_json(saved.read_text())
    return studies.compile_study(
        req.model_copy(update={"reviewed_versions": None}), server.BASE
    )[0][0]


def test_resource_preset_and_comparison(resource_config, scarcity_config):
    from genesis.engine import available, prepare_turn

    j, k = scarcity_config, resource_config
    assert j.assignments == k.assignments
    left, right = island(j), island(k)
    baseline = right.model_copy(deep=True)
    for region in baseline.atlas["ecology"]["regions"].values():
        assert region.pop("coast")["stock"] > 0
    assert len(baseline.atlas["generations"].pop("relationships")) == 100
    assert baseline.atlas.pop("explicit_resources") and left == baseline
    left.tick = right.tick = 1
    before = prepare_turn(left, j, "a062")
    after = prepare_turn(right, k, "a062")
    assert "available_now" not in before["resource_choices"]
    variants = {
        v["properties"]["action"]["enum"][0]: v for v in available(after)["anyOf"]
    }
    for verb in [
        "catch_crab",
        "catch_fish",
        "collect_sand",
        "gather_wood",
        "hunt_bird",
    ]:
        assert all(
            arg not in variants[verb]["properties"] for arg in ["target", "resource"]
        )
    assert not {"fish", "collect", "move", "hunt", "gather"} & variants.keys()
    assert any(x.startswith("move_to_forest_") for x in variants)
    assert matched(History(j=j, k=k), "j", "k", 5)["resource_pair"]


def test_resource_depletion_and_memory(resource_config):
    from genesis import agency
    from genesis.engine import prepare_turn, take_turn

    c = resource_config
    w = island(c)
    k = "a062"
    beach = w.agents[k].location
    forest = beach.replace("beach", "forest")
    w.tick = 1
    w.sites[beach].stock.update(wood=0, food=0)
    agency.clock(w)
    start = prepare_turn(w, c, k)
    guide = start["resource_choices"]
    assert guide["unavailable"]["wood"] == "depleted here"
    assert guide["unavailable"]["water"] == "no local source"
    assert "gather_wood" not in guide["available_now"]
    assert "collect_sand" in guide["available_now"]
    assert not guide["previously_seen"]
    assert act_i(w, c, 1, k, "gather_wood")["outcome"] == "unavailable"
    assert act_i(w, c, 1, k, "move_to_" + forest)["outcome"] == "accepted"
    assert w.agents[k].inventory["wood"] == 0
    w.tick = 5
    agency.clock(w)
    w.atlas["ecology"]["sites"][beach]["stock"]["sand"] = 0
    w.sites[forest].stock["wood"] = 1
    ctx = prepare_turn(w, c, k)
    remembered = ctx["resource_choices"]["previously_seen"]["sand"]
    assert (
        remembered["site"] == beach
        and remembered["hour"] == 1
        and remembered["then"] > 0
    )
    # Stock was visible at decision time but was exhausted by another resident.
    w.sites[forest].stock["wood"] = 0
    e = take_turn(
        w,
        c,
        k,
        None,
        prepared=ctx,
        result=(json.dumps({"action": "gather_wood", "summary": "Gather wood"}), {}),
    )
    assert e["outcome"] == "unavailable" and w.agents[k].inventory["wood"] == 0
    w.sites[forest].stock["wood"] = 5
    assert act_i(w, c, 9, k, "gather_wood")["harvest"] == 3
    assert w.agents[k].inventory["wood"] == 3
    assert not w.atlas["ecology"]["bags"].get(k)


def test_resource_retry_and_replay(resource_config, monkeypatch):
    from genesis.__main__ import LocalModels
    from genesis.replay import Recorded

    c = resource_config
    w = island(c)
    finn, val, gus = "a062", "a061", "a063"
    loc = w.agents[finn].location
    w.sites[loc].stock.update(wood=0, food=0)
    forest = loc.replace("beach", "forest")

    def decide(model, ctx, schema):
        k = ctx["id"]
        data = {"action": "rest", "summary": "Rest", "goal": "Rest"}
        if k == finn:
            data.update(
                action="collect_sand",
                summary="Finn is gathering wood from the forest to help with storm prep and is looking for additional hands to move the wood quickly.",
            )
            if "reconsider_choice" in ctx:
                data.update(
                    action="move_to_" + forest,
                    summary="Move to the forest to gather wood later",
                )
        if k == val:
            data.update(
                action="collect_sand",
                summary="Val proposes collaborating with Finn to gather wood for storm preparation.",
                speech={"target": gus, "message": "Wrong choice"},
            )
        if k == gus:
            data.update(
                action="collect_sand",
                summary="Collecting sand for shelter construction.",
                plan="Get wood next",
            )
        return json.dumps(data), {"input_tokens": 9, "output_tokens": 5, "attempts": 1}

    monkeypatch.setattr("genesis.__main__.Ollama.decide", decide)
    models = LocalModels(c)
    monkeypatch.setattr(
        models.scheduler, "batch", lambda requests, fn: [fn(*r) for r in requests]
    )
    end, events = advance(w, c, models)
    rows = {e["actor"]: e for e in events}
    assert rows[finn]["resource_action"] == "move_to_" + forest
    assert (
        end.agents[finn].location == forest and end.agents[finn].inventory["wood"] == 0
    )
    assert rows[val]["outcome"] == "resource_mismatch"
    assert "choice_warning" in rows[val] and rows[val]["usage"]["attempts"] == 2
    assert not any(e["trigger"] == "alongside" for e in events)
    assert end.atlas["ecology"]["bags"] == {gus: {"sand": 1}}
    assert (
        rows[gus]["usage"]["attempts"] == 1
        and rows[gus]["proposal"]["target"] == "sand"
    )
    assert advance(w, c, Recorded(events)) == (end, events)


@pytest.mark.parametrize(
    ("action", "summary", "product"),
    [
        ("catch_crab", "Catch a crab for dinner", "food"),
        ("catch_fish", "Catch fish here", "food"),
        ("hunt_bird", "Hunt a bird for food", "food"),
        ("collect_sand", "Gather sand to make glass", "sand"),
        ("collect_sand", "Gather wood from the sand", None),
        ("collect_sand", "Catch shellfish here", None),
        ("collect_sand", "Gather water", None),
    ],
)
def test_named_harvest(resource_config, action, summary, product):
    from genesis.engine import take_turn

    w = island(resource_config)
    w.tick = 1
    raw = json.dumps({"action": action, "summary": summary})
    e = take_turn(w, resource_config, "a062", None, result=(raw, {}))
    if product:
        assert (
            e["outcome"] == "accepted" and e["product"] == product and e["harvest"] >= 1
        )
    else:
        assert e["outcome"] == "resource_mismatch" and "harvest" not in e
        assert not w.atlas["ecology"]["bags"]


def test_coastal_observations(resource_config, scarcity_config):
    from genesis import coastal
    from genesis.engine import prepare_turn

    c = resource_config
    w = island(c)
    k = "a062"
    home = w.agents[k].location
    ring = w.atlas["coasts"]
    east = ring[(ring.index(home) + 1) % len(ring)]
    far = ring[(ring.index(home) + 2) % len(ring)]
    weather = w.atlas["survival"]["weather"]
    weather[home.split("_")[1]] = "fair"
    w.tick = 17
    coastal.coast(w, far)["fire"] = 16
    coastal.environment(w)
    obs = prepare_turn(w, c, k)
    notes = str(obs["ecology"]["coast"])
    assert "birds" in notes and "school" in notes and "smoke" not in notes
    assert east not in str(obs) and "boat" not in str(obs)
    assert "catch_offshore_fish" not in obs["resource_choices"]["available_now"]
    assert act_i(w, c, 17, k, "catch_offshore_fish")["outcome"] == "unavailable"
    w.atlas["ecology"]["sites"][home]["stock"]["fish"] -= 1
    coastal.coast(w, east).update(fire=24, marks=[1, 21])
    w.tick = 25
    coastal.environment(w)
    notes = str(prepare_turn(w, c, k)["ecology"]["coast"])
    assert (
        "smoke rises on the east" in notes
        and "cut marks" in notes
        and "thinned" in notes
    )
    weather[home.split("_")[1]] = "storm"
    coastal.environment(w)
    assert "smoke" not in str(coastal.coast(w, home)["notes"])
    seen = set()
    weather[home.split("_")[1]] = "fair"
    for day in range(100):
        w.tick = day * 24 + 1
        coastal.environment(w)
        seen.update(coastal.coast(w, home)["notes"])
    assert "unfamiliar wood" in str(seen) and "mountain" in str(seen)
    w.agents[k].location = home.replace("beach", "forest")
    assert "coast" not in prepare_turn(w, c, k)["ecology"]
    j = island(scarcity_config)
    j.tick = 17
    j.atlas["artifacts"][k] = ["water transport"]
    old = prepare_turn(j, scarcity_config, k)
    assert "coast" not in old["ecology"] and "offshore_fish" not in str(old)


def test_offshore_round_trip(resource_config):
    from genesis import coastal, ecology
    from genesis.engine import prepare_turn

    c = resource_config
    w = island(c)
    k = "a062"
    loc = w.agents[k].location
    w.tick = 1
    w.atlas["artifacts"][k] = ["water transport"]
    pool = coastal.coast(w, loc)
    shore = w.atlas["ecology"]["sites"][loc]["stock"]
    shore["fish"] = 0
    pool["stock"] = 10
    inv = w.agents[k].inventory
    initial = inv["food"]
    assert (
        "catch_offshore_fish"
        in prepare_turn(w, c, k)["resource_choices"]["available_now"]
    )
    w.atlas["survival"]["weather"][loc.split("_")[1]] = "storm"
    for t in range(1, 101, 4):
        if not pool["stock"]:
            break
        e = act_i(w, c, t, k, "catch_offshore_fish")
        assert e["outcome"] in ("accepted", "rough_seas"), e["outcome"]
        if e["outcome"] == "rough_seas":
            assert e["injury"] and not e["harvest"]
    assert pool["injuries"] and pool["caught"] == 10
    assert inv["food"] == initial + 10 and shore["fish"] == 0
    assert w.agents[k].location == loc and not w.atlas["passages"]
    assert act_i(w, c, 105, k, "catch_offshore_fish")["outcome"] == "unavailable"
    w.tick = 24
    ecology.environment(w)
    assert not pool["stock"]
    pool["stock"] = 5
    w.tick = 48
    ecology.environment(w)
    assert pool["stock"] == 6


def test_006k_invent_before_fishing(resource_config):
    from genesis.engine import prepare_turn, take_turn

    c = resource_config
    w = island(c)
    k = "a034"
    w.agents[k].inventory["wood"] = 3
    e = act_i(
        w,
        c,
        1,
        k,
        "design",
        title="Fishing raft",
        target="reach deep fish",
        message="Float tied logs with a load",
    )
    assert e["stage"] == "proposed"
    assert act_i(w, c, 13, k, "test", target=e["project"])["stage"] == "proposed"
    assert act_i(w, c, 17, k, "test", target=e["project"])["stage"] == "validated"
    assert "offshore" not in prepare_turn(w, c, k)["ecology"]
    assert (
        act_i(w, c, 21, k, "produce", target=e["project"])["artifact"]
        == "water transport"
    )
    assert (
        "catch_offshore_fish"
        in prepare_turn(w, c, k)["resource_choices"]["available_now"]
    )
    assert "offshore" not in prepare_turn(w, c, "a035")["ecology"]
    w.tick = 25
    raw = json.dumps(
        {"action": "catch_offshore_fish", "summary": "Catch offshore fish for dinner"}
    )
    event = take_turn(
        w, c, k, None, result=(raw, {"input_tokens": 10, "output_tokens": 10})
    )
    assert event["outcome"] in {"accepted", "rough_seas"}
    assert act_i(w, c, 29, k, "travel", target="west")["outcome"] == "accepted"
    assert k in w.atlas["passages"]


def test_006k_remembers_cleo_after_moving(resource_config, scarcity_config):
    from genesis import choice_review
    from genesis.engine import (
        ResourceProposal,
        accompanying_speech,
        available,
        prepare_turn,
        take_turn,
    )
    from genesis.gateway import build_messages

    cleo, grace, noah = "a051", "a042", "a056"
    invitation = "Grace, I’m heading to the fields—want to check if we can start prepping for planting? Know of any recent pests or soil changes?"
    mistaken = "Noah, I saw your message about checking the fields. I have some experience in farming—would you like help scouting for pests or soil changes? I can bring a bit of food to share if that helps."
    for c in (scarcity_config, resource_config):
        w = island(c)
        w.tick = 1
        raw = json.dumps(
            {
                "action": "move_to_"
                + w.agents[cleo].location.replace("beach", "fields")
                if c == resource_config
                else "rest",
                "summary": "Head to the fields",
                "speech": {
                    "target": grace,
                    "message": invitation,
                    "intent": "question",
                },
            }
        )
        events = list(
            accompanying_speech(w, [prepare_turn(w, c, cleo)], {cleo: (raw, {})})
        )
        assert events[0]["outcome"] == "accepted"
        w.agents[cleo].location = w.agents[cleo].location.replace("beach", "fields")
        w.tick = 9
        w.agents[grace].turns = 2
        ctx = prepare_turn(w, c, grace)
        schema = available(ctx)
        prompt = json.loads(build_messages(ctx, schema)[1]["content"])
        note = prompt["social_life"]["recent_messages"][0]
        assert note["from"] == cleo and note["text"] == invitation and note["hour"] == 1
        assert cleo not in ctx["peers"] and ctx["peers"][noah] == "Noah"
        bad = json.dumps(
            {
                "action": "say",
                "target": noah,
                "message": mistaken,
                "summary": "Offer help",
            }
        )
        usage = {"input_tokens": 10, "output_tokens": 10}
        e = take_turn(w, c, grace, None, prepared=ctx, result=(bad, usage))
        if c == scarcity_config:
            assert "speaker_name" not in note and e["outcome"] == "accepted"
            continue
        assert note["speaker_name"] == "Cleo" and not note["can_address_now"]
        assert w.agents[cleo].location not in str(note)
        assert e["outcome"] == "speaker_mismatch" and "Noah" in e["choice_warning"]
        assert grace not in w.atlas["community"][noah]["inbox"]
        work = json.dumps(
            {
                "action": "catch_crab",
                "summary": "Catch crab",
                "speech": {"target": noah, "message": mistaken[:100]},
            }
        )
        assert not list(accompanying_speech(w, [ctx], {grace: (work, usage)}))
        assert (
            take_turn(w, c, grace, None, prepared=ctx, result=(work, usage))["outcome"]
            == "accepted"
        )
        new = json.dumps(
            {
                "action": "say",
                "target": noah,
                "message": "Noah, Cleo asked about pests. Want to help?",
                "summary": "Invite Noah",
            }
        )

        def decide(obs, schema, new=new, bad=bad, usage=usage):
            if "reconsider_choice" in obs:
                assert "Noah" in obs["reconsider_choice"]["reason"]
                return new, usage
            return bad, usage

        result = choice_review.review(decide, ctx, schema, ResourceProposal)
        assert result[0] == new and result[1]["input_tokens"] == 20
        assert (
            take_turn(w, c, grace, None, prepared=ctx, result=result)["outcome"]
            == "accepted"
        )
        assert (
            w.atlas["community"][noah]["inbox"][grace]["text"]
            == json.loads(new)["message"]
        )


def test_006k_group_listener_is_not_sender(resource_config):
    from genesis.engine import prepare_turn, take_turn

    c = resource_config
    w = island(c)
    w.tick = 1
    k = "a001"
    ctx = prepare_turn(w, c, k)
    first, second = list(ctx["peers"])[:2]
    raw = json.dumps(
        {
            "action": "say",
            "target": first,
            "audience": [second],
            "message": "I will find water.",
            "summary": "Promise water",
            "intent": "promise",
        }
    )
    assert (
        take_turn(w, c, k, None, prepared=ctx, result=(raw, {}))["outcome"]
        == "accepted"
    )
    w.tick = 2
    ctx = prepare_turn(w, c, first)
    assert second in ctx["reply_to"] and ctx["discussion"]["previous_senders"] == [k]
    for note in (ctx["discussion"]["recent"][0], ctx["learning"]["commitments"][0]):
        assert note["speaker_name"] == w.agents[k].name and note["can_address_now"]
        assert note["listeners"][second] == w.agents[second].name
    assert "speaker_name" not in w.atlas["dialogue"][first]["recent"][0]
    for target in (second, k):
        raw = json.dumps(
            {
                "action": "say",
                "target": target,
                "message": "Thanks for your message!",
                "summary": "Reply",
            }
        )
        e = take_turn(w, c, first, None, prepared=ctx, result=(raw, {}))
        assert e["outcome"] == ("accepted" if target == k else "speaker_mismatch")
    w.agents[k].location = w.agents[k].location.replace("beach", "fields")
    w.agents[second].location = w.agents[k].location
    w.tick = 5
    ctx = prepare_turn(w, c, first)
    assert ctx["learning"]["commitments"][0]["can_address_now"] is False
    assert ctx["discussion"]["past_exchange"][-1]["listeners"][k] == w.agents[k].name


def test_006k_reply_review_and_replay(resource_config, monkeypatch):
    from genesis.__main__ import LocalModels
    from genesis.replay import Recorded

    c = resource_config
    w = island(c)
    sender, listener, witness = "a001", "a002", "a003"

    def decide(model, ctx, schema):
        data = {"action": "rest", "summary": "Rest"}
        if ctx["hour"] == 1 and ctx["id"] in (listener, witness):
            data.update(action="catch_fish", summary="Catch fish")
        if ctx["hour"] == 1 and ctx["id"] == sender:
            data.update(
                action="say",
                target=listener,
                audience=[witness],
                message="Where is the spring?",
                summary="Ask",
            )
        if ctx["hour"] == 2 and ctx["id"] == listener:
            data.update(
                action="say",
                target=sender if "reconsider_choice" in ctx else witness,
                message="Thanks for your question. I can help.",
                summary="Reply",
            )
        return json.dumps(data), {"input_tokens": 9, "output_tokens": 5, "attempts": 1}

    monkeypatch.setattr("genesis.__main__.Ollama.decide", decide)
    models = LocalModels(c)
    monkeypatch.setattr(
        models.scheduler, "batch", lambda requests, fn: [fn(*r) for r in requests]
    )
    before, _ = advance(w, c, models)
    after, events = advance(before, c, models)
    reply = next(e for e in events if e["actor"] == listener)
    assert reply["trigger"] == "reply" and reply["outcome"] == "accepted"
    assert reply["proposal"]["target"] == sender and reply["usage"]["attempts"] == 2
    assert listener not in after.atlas["community"][witness]["inbox"]
    assert advance(before, c, Recorded(events)) == (after, events)


def test_verified_travel_and_plans(resource_config):
    from genesis.engine import prepare_turn, take_turn

    c = resource_config
    w = island(c)
    k = "a042"
    beach = w.agents[k].location
    fields = beach.replace("beach", "fields")
    forest = beach.replace("beach", "forest")
    w.tick = 1
    w.agents[k].turns = 2
    ctx = prepare_turn(w, c, k)
    noah = "a056"
    assert ctx["peers"][noah] == "Noah"

    def say(msg, summary="Talk about scouting"):
        raw = json.dumps(
            {
                "action": "say",
                "target": noah,
                "message": msg,
                "summary": summary,
                "plan": "Scout the fields",
            }
        )
        return take_turn(w, c, k, None, prepared=ctx, result=(raw, {}))

    e = say(
        "Noah, I’ve moved to the fields to meet you at dawn. The sunrise will help spot pests, and I’ve brought food for both of us. Let’s start at the far end—less likely to be disturbed.",
        f"Moved to {fields} to scout.",
    )
    assert e["outcome"] == "unverified_claim" and beach in e["choice_warning"]
    assert k not in w.atlas["community"][noah]["inbox"]
    assert say("Noah, I’m at the fields.")["outcome"] == "unverified_claim"
    assert say("I have gathered wood.")["outcome"] == "unverified_claim"
    assert say("I gave you food.")["outcome"] == "unverified_claim"
    assert say("I built a shelter.")["outcome"] == "unverified_claim"
    assert say("Noah, I’ll go to the fields. Can Cleo help?")["outcome"] == "accepted"
    w.tick = 5
    ctx = prepare_turn(w, c, k)
    assert (
        ctx["verified"]["here_now"] == beach
        and ctx["verified"]["last_message_attempt"]["message_only"]
    )
    assert ctx["intentions_only"]["plan"] == "Scout the fields"
    assert "work_turns" not in ctx["verified"]
    e = act_i(w, c, 5, k, "move_to_" + forest)
    assert e["outcome"] == "accepted"
    assert forest not in ctx["local"]["visited"]
    w.agents[noah].location = forest
    w.tick = 9
    ctx = prepare_turn(w, c, k)
    assert ctx["verified"]["work_turns"][-1]["moved_from"] == beach
    assert say("Noah, I’ve moved to the forest.")["outcome"] == "accepted"
    assert act_i(w, c, 13, k, "gather_wood")["outcome"] == "accepted"
    w.tick = 17
    ctx = prepare_turn(w, c, k)
    assert ctx["verified"]["work_turns"][-1]["harvested"]["wood"] > 0
    assert say("I have gathered wood.")["outcome"] == "accepted"


def test_006k_names_and_speech_before_work(resource_config):
    from genesis.dialogue import address_conflict
    from genesis.engine import accompanying_speech, prepare_turn, take_turn

    c = resource_config
    w = island(c)
    val = "a061"
    w.tick = 1
    ctx = prepare_turn(w, c, val)
    finn = "a062"
    felix = next(k for k, v in w.agents.items() if v.name == "Felix")
    assert felix in ctx["peers"]
    for text in (
        "Finn, let's gather wood for storm prep.",
        "I'll gather some wood for storm prep. Finn, could you help me?",
        "Can you help, Finn?",
    ):
        assert address_conflict(ctx, text, [felix])
        assert not address_conflict(ctx, text, [felix, finn])
    assert not address_conflict(ctx, "Felix, can you ask Finn to help?", [felix])
    raw = json.dumps(
        {
            "action": "catch_crab",
            "summary": "Catch crab",
            "speech": {"target": felix, "message": "Finn, please help!"},
        }
    )
    assert not list(accompanying_speech(w, [ctx], {val: (raw, {})}))
    e = take_turn(w, c, val, None, prepared=ctx, result=(raw, {}))
    assert e["outcome"] == "accepted" and e["speech_withheld"] and e["harvest"]
    assert val not in w.atlas["community"][felix]["inbox"]
    raw = json.dumps(
        {
            "action": "say",
            "target": felix,
            "summary": "Ask for help",
            "message": "Felix, please help!",
            "also": [{"target": finn, "message": "Felix, please help!"}],
        }
    )
    assert (
        take_turn(w, c, val, None, prepared=ctx, result=(raw, {}))["outcome"]
        == "speaker_mismatch"
    )


def test_006k_relationships_are_voluntary(resource_config, scarcity_config):
    from genesis import kinship
    from genesis.engine import available, prepare_turn

    c = resource_config
    w = island(c)
    a, b = "a001", "a002"
    g = w.atlas["generations"]
    profiles = g["relationships"]
    assert profiles[a]["preferences"] == profiles["a021"]["preferences"]
    scores = [v["preferences"]["children"] for v in profiles.values()]
    assert min(scores) < 25 and max(scores) > 75
    assert not w.agents[a].goal and not w.atlas["births"]
    assert "relationships" not in island(scarcity_config).atlas["generations"]
    assert (
        act_i(w, c, 1, a, "say", target=b, message="Will you join me?")["outcome"]
        == "accepted"
    )
    assert not profiles[a]["ties"]
    assert (
        act_i(w, c, 2, b, "say", target=a, message="Let's talk.")["outcome"]
        == "accepted"
    )
    assert profiles[a]["ties"][b] and profiles[b]["ties"][a]
    assert (
        act_i(w, c, 5, a, "invite", target=b, pact="family", title="Care together")[
            "outcome"
        ]
        == "accepted"
    )
    w.tick = 9
    ctx = prepare_turn(w, c, b)
    assert ctx["family"]["family_invitations"] == {a: "Care together"}
    assert ctx["family"]["preferences"] == profiles[b]["preferences"]
    assert not ctx["family"]["partners"]
    assert not any(
        v["properties"]["action"]["enum"] == ["parent"] for v in available(ctx)["anyOf"]
    )
    assert act_i(w, c, 9, b, "refuse", target=a)["outcome"] == "accepted"
    assert not w.agents[a].pacts and not w.atlas["births"]
    assert act_i(w, c, 13, a, "parent", target=b)["outcome"] != "accepted"
    young = prepare_turn(w, c, a)["personal"]["motivation_now"]["legacy"]
    w.agents[a].age = 80
    older = prepare_turn(w, c, a)
    assert older["personal"]["motivation_now"]["legacy"] > young
    assert w.agents[a].goal == ""
    kinship.bond(w, a, b, 50)
    w.atlas["survival"]["people"][b]["health"] = 45
    worried = prepare_turn(w, c, a)
    assert worried["personal"]["motivation_now"]["fear_of_loss"] > 0
    w.agents[b].location = w.sites[w.agents[a].location].routes[0]
    assert b not in prepare_turn(w, c, a)["family"]["nearby_ties"]


def test_006k_family_care_and_replay(resource_config):
    from genesis import generations, survival
    from genesis.engine import prepare_turn
    from genesis.replay import Recorded

    c = resource_config
    w = island(c)
    a, b = "a001", "a002"
    script = FamilyScript(
        c,
        {
            (1, a): {
                "action": "invite",
                "target": b,
                "pact": "family",
                "title": "Share care",
            },
            (5, b): {"action": "agree", "target": a},
            (9, a): {"action": "parent", "target": b},
        },
    )
    for hour in range(1, 10):
        prev = w
        w, events = advance(w, c, script)
        if hour in {1, 5, 9}:
            assert advance(prev, c, Recorded(events)) == (w, events)
        if hour < 9:
            assert not w.atlas["births"]
    child = next(iter(w.atlas["births"]))
    g = w.atlas["generations"]
    profiles = g["relationships"]
    assert g["depth"][child] == 2 and profiles[child]["ties"][a] > 0
    assert not profiles[a]["care_given"]
    w.tick = 13
    w.agents[child].needs["water"] = 49
    w.agents[a].inventory["water"] = 3
    ctx = prepare_turn(w, c, a)
    assert not ctx["family"]["partners"]
    assert ctx["family"]["nearby_ties"][child]["needs_supplies"] == ["water"]
    assert ctx["personal"]["motivation_now"]["protect_dependents"] > 0
    before = w.agents[a].inventory["water"]
    generations.care(w, child)
    assert (
        w.agents[a].inventory["water"] == before - 1
        and w.agents[child].inventory["water"] == 1
    )
    assert profiles[a]["care_given"] == 1
    control = w.model_copy(deep=True)
    control.atlas["generations"]["relationships"][a].pop("last_care")
    survival.finish(control)
    survival.finish(w)
    joy = profiles[a]["care_joy"]
    assert 0 < joy <= 6
    assert (
        w.atlas["survival"]["people"][a]["happiness"]
        == control.atlas["survival"]["people"][a]["happiness"] + joy
    )
    w.tick += 24
    survival.finish(w)
    assert profiles[a]["care_joy"] == 0
    w.tick = 129
    assert b in prepare_turn(w, c, a)["family"]["partners"]
    assert (
        act_i(w, c, 129, b, "leave_pact", target=a, pact="family")["outcome"]
        == "accepted"
    )
    assert act_i(w, c, 133, a, "parent", target=b)["outcome"] != "accepted"


def test_006k_third_generation_and_legacy(resource_config):
    from genesis import agency, archipelago, generations
    from genesis.engine import prepare_turn

    c = resource_config
    w = island(c)
    a, b, other = "a001", "a002", "a003"
    assert (
        act_i(w, c, 1, a, "invite", target=b, pact="family", title="Care together")[
            "outcome"
        ]
        == "accepted"
    )
    assert act_i(w, c, 5, b, "agree", target=a)["outcome"] == "accepted"
    child = act_i(w, c, 9, a, "parent", target=b)["birth"]
    assert not generations.eligible(w, child, a)
    assert (
        act_i(w, c, 13, other, "invite", target=child, pact="family", title="Home")[
            "outcome"
        ]
        != "accepted"
    )
    w.atlas["methods"][a] = ["agriculture"]
    w.tick = 14
    agency.clock(w)
    assert "agriculture" in w.atlas["methods"][child]
    # Stage the last birthday, then let the normal clock cross into adulthood.
    w.agents[child].age = 17
    w.tick = 9 + 18 * 120
    list(archipelago.clock(w))
    assert w.agents[child].age == 18
    assert (
        act_i(w, c, 2173, child, "invite", target=other, pact="family", title="Home")[
            "outcome"
        ]
        == "accepted"
    )
    assert act_i(w, c, 2177, other, "agree", target=child)["outcome"] == "accepted"
    grandchild = act_i(w, c, 2181, child, "parent", target=other)["birth"]
    assert w.atlas["generations"]["depth"][grandchild] == 3
    assert not generations.eligible(w, grandchild, b)
    assert w.atlas["generations"]["relationships"][grandchild]["ties"][child] > 0
    w.agents[a].inventory["wood"] = 3
    archipelago.death(w, a, "End of lifespan")
    assert w.atlas["agency"][child]["grief"] > 0
    w.tick = 2185
    ctx = prepare_turn(w, c, child)
    assert not ctx["family"]["estates"]
    assert w.atlas["generations"]["estates"][a]["collected"][child] == 2181
    assert w.agents[child].inventory["wood"] == 3


def test_006k_night_shifts_and_silence(resource_config):
    from genesis.engine import available, prepare_turn
    from genesis.replay import Recorded

    c = resource_config
    w = island(c)
    a, b = "a001", "a002"
    w.tick = 16
    script = FamilyScript(
        c,
        {
            (17, a): {
                "action": "say",
                "target": b,
                "message": "Keep watch",
                "stay_awake": True,
            },
            (17, b): {"action": "say", "target": a, "message": "Are you there?"},
            (18, a): {"action": "silence"},
            (21, a): {"action": "say", "target": b, "message": "Still here"},
        },
    )
    for t in range(17, 26):
        prev = w
        w, events = advance(prev, c, script)
        if t in (17, 18, 21, 22):
            assert advance(prev, c, Recorded(events)) == (w, events)
        v = w.atlas["survival"]["people"]
        if t == 17:
            assert v[b]["sleep"] == 8 and v[a]["sleep"] == 0
            assert w.atlas["next_round_size"] == 1
            assert set(
                available(prepare_turn(w.model_copy(deep=True), c, a))["anyOf"][0][
                    "properties"
                ]
            ) >= {"stay_awake"}
        if t == 18:
            assert len(events) == 1 and events[0]["proposal"]["action"] == "silence"
            assert events[0]["outcome"] == "accepted" and not v[a]["sleep"]
            assert "rest" not in events[0]["observation"]["actions"]
        if t == 21:
            assert len(events) == 1 and v[a]["sleep"] == 4
        if 21 < t < 25:
            assert not events
        if t == 25:
            assert (
                len(events) == 100
                and v[a]["hours_slept"] == 4
                and v[b]["hours_slept"] == 8
            )


def test_006k_stress_and_recovery(resource_config, scarcity_config):
    from genesis import survival

    for c in (resource_config, scarcity_config):
        w = island(c)
        p = w.agents["a001"]
        v = w.atlas["survival"]["people"]["a001"]
        p.inventory.update(food=100, water=100)
        for h in range(1, 81):
            w.tick = h
            survival.tick_person(w, "a001")
            if c == resource_config:
                from genesis import recovery

                recovery.bedtime(w)
            if h == 53:
                assert v["illness"] == (0 if c == resource_config else 50)
        if c == resource_config:
            assert v["health"] == 100 and v["hours_slept"] == 24
        else:
            assert v["health"] == 0
    w = island(resource_config)
    v = w.atlas["survival"]["people"]["a001"]
    p = w.agents["a001"]
    v.update(fatigue=98)
    survival.tick_person(w, "a001")
    assert v["sleep"] == 4 and v["forced_sleeps"] == 1
    for _ in range(4):
        survival.tick_person(w, "a001")
    assert v["fatigue"] < 50 and v["sleep"] == 0
    v.update(fatigue=0, illness=0, exposure=90)
    w.atlas["survival"]["weather"][p.location.split("_")[1]] = "storm"
    for _ in range(10):
        survival.tick_person(w, "a001")
    assert v["illness"] == 6
    v.update(exposure=0, sleep=1)
    w.atlas["survival"]["weather"][p.location.split("_")[1]] = "fair"
    survival.tick_person(w, "a001")
    assert v["illness"] == 3 and v["stress_hours"] == 0
    survival.tick_person(w, "a001")
    assert v["illness"] == 2


def test_006k_distress_is_local_and_water_still_matters(resource_config):
    from genesis import survival
    from genesis.engine import prepare_turn

    w = island(resource_config)
    w.tick = 5
    p = w.agents["a001"]
    p.inventory["water"] = 0
    p.needs["water"] = 100
    ctx = prepare_turn(w, resource_config, "a001")
    assert "Death in about 25 hours" in ctx["priority"]["warning"]
    other = prepare_turn(w, resource_config, "a002")
    assert "critical thirst" in other["personal"]["symptoms_nearby"]["a001"]
    assert "a001" not in prepare_turn(w, resource_config, "a021")["peers"]
    for _ in range(25):
        cause = survival.tick_person(w, "a001")
    assert cause == "dehydration"


@pytest.fixture
def aid_config(config):
    from pathlib import Path

    saved = Path(__file__).resolve().parents[1] / "experiments/studies/006L.json"
    req = studies.Study.model_validate_json(saved.read_text())
    return studies.compile_study(
        req.model_copy(update={"reviewed_versions": None}), server.BASE
    )[0][0]


def test_006l_mixed_founders(aid_config, resource_config):
    from collections import Counter

    from genesis.engine import available, prepare_turn

    k, c = resource_config, aid_config
    left, right = island(k), island(c)
    assert (
        left.agents == right.agents
        and left.sites == right.sites
        and k.origins == c.origins
    )
    assert Counter(k.assignments.values()) == Counter(c.assignments.values())
    for g in "ABCDE":
        assert Counter(c.model_for(x) for x in c.origins if c.origins[x] == g) == {
            m: n // 5 for m, n in studies.TEMPLATES["006L"][1].items()
        }
    for key, name in zip(["a061", "a062", "a063"], ["Val", "Finn", "Gus"], strict=True):
        assert right.agents[key].name == name and c.origins[key] == "D"
        assert c.model_for(key) == k.model_for(key) == studies.MUNIN
    for w, conf in [(left, k), (right, c)]:
        w.tick = 1
        ctx = prepare_turn(w, conf, "a061")
        assert ("mutual_aid" in ctx) == (conf == c)
        assert ("promise_water" in str(available(ctx))) == (conf == c)
    assert matched(History(k=k, l=c), "k", "l", 5)["aid_pair"]


def test_006l_requests_reciprocity_and_privacy(aid_config):
    from genesis import aid
    from genesis.engine import prepare_turn

    c = aid_config
    w = island(c)
    w.tick = 1
    donor, other = "a061", "a062"
    w.agents[other].needs["water"] = 60
    ctx = prepare_turn(w, c, donor)
    assert "thirst" in ctx["personal"]["symptoms_nearby"][other]
    assert "symptoms_nearby" not in prepare_turn(w, c, "a001")["personal"]

    def say(k, t, intent):
        e = act_i(w, c, 1, k, "say", target=t, message="Water?", intent=intent)
        assert e["outcome"] == "accepted"

    say(other, donor, "ask_water")
    say(donor, other, "promise_water")
    s = w.atlas["aid"]
    assert len(s["open"]) == 1 and s["open"][0]["kind"] == "promise"
    assert not aid.state(w, other)["gratitude"]
    assert (
        act_i(w, c, 5, donor, "give", target=other, resource="water")["outcome"]
        == "accepted"
    )
    assert w.agents[other].inventory["water"] == 3 and not s["open"]
    assert prepare_turn(w, c, other)["personal"]["motivation_now"]["reciprocate"] > 0
    assert (
        act_i(w, c, 9, other, "give", target=donor, resource="food")["outcome"]
        == "accepted"
    )
    stats = s["counts"][w.agents[donor].location]
    assert stats == {
        "ask": 1,
        "promise": 1,
        "water": 1,
        "food": 1,
        "kept": 1,
        "returned": 1,
    }


def test_006l_loss_and_broken_promises(aid_config):
    from genesis import aid, archipelago

    c = aid_config
    w = island(c)
    k, t = "a061", "a062"
    act_i(
        w, c, 1, k, "say", target=t, message="I promise water", intent="promise_water"
    )
    w.tick = 25
    aid.close(w)
    assert aid.state(w, k)["guilt"] > 0
    assert aid.state(w, t)["memory"][-1]["result"] == "missed promise"
    w.atlas["methods"][k] = ["toolmaking", "irrigation"]
    w.atlas["methods"][t] = ["irrigation"]
    archipelago.death(w, k, "dehydration")
    assert w.atlas["aid"]["losses"][k]["last_methods"] == ["toolmaking"]
    assert w.atlas["methods"][t] == ["irrigation"]
    assert aid.state(w, t)["memory"][-1]["result"] == "lost neighbour"
    assert not aid.state(w, "a001")["memory"]


def test_006l_storehouse_and_requests(aid_config):
    from genesis import aid, scarcity
    from genesis.engine import prepare_turn

    c = aid_config
    w = island(c)
    donor, other = "a061", "a062"
    loc = w.agents[donor].location
    w.tick = 1
    assert "storehouse" not in prepare_turn(w, c, donor)
    assert act_i(w, c, 1, donor, "use", target="store water")["outcome"] != "accepted"
    scarcity.install(w, donor, "storehouse", {})
    assert act_i(w, c, 5, donor, "use", target="store water")["outcome"] == "accepted"
    assert act_i(w, c, 9, other, "use", target="take water")["outcome"] == "accepted"
    assert w.agents[other].inventory["water"] == 4
    stats = w.atlas["aid"]["counts"][loc]
    assert stats == {"store": 2, "take": 2}
    assert (
        act_i(
            w,
            c,
            13,
            other,
            "say",
            target=donor,
            message="Food please",
            intent="ask_food",
        )["outcome"]
        == "accepted"
    )
    w.agents[donor].location = w.sites[loc].routes[0]
    w.tick = 17
    aid.close(w)
    assert stats["left"] == 1 and not stats.get("missed")
    assert aid.state(w, other)["memory"][-1]["result"] == "left after request"


def test_006l_aid_speech_replays(aid_config):
    from genesis.replay import Recorded

    c = aid_config

    class Local:
        def decide(self, ctx, schema):
            q = {"action": "catch_fish", "summary": "Catch fish"}
            if ctx["id"] == "a061":
                q["speech"] = {
                    "target": "a062",
                    "intent": "ask_water",
                    "message": "Can you spare water?",
                }
            if "reply_to" in ctx:
                q = {
                    "action": "say",
                    "summary": "Offer",
                    "intent": "promise_water",
                    "target": "a061",
                    "message": "I'll bring water.",
                }
            return json.dumps(q), {"input_tokens": 1, "output_tokens": 1}

    w = island(c)
    for kind in ["ask", "promise"]:
        nxt, events = advance(w, c, Local())
        assert nxt.atlas["aid"]["open"][0]["kind"] == kind
        assert advance(w, c, Recorded(events)) == (nxt, events)
        w = nxt


@pytest.fixture
def civic_config(config):
    from pathlib import Path

    saved = Path(__file__).resolve().parents[1] / "experiments/studies/006M.json"
    req = studies.Study.model_validate_json(saved.read_text())
    return studies.compile_study(
        req.model_copy(update={"reviewed_versions": None}), server.BASE
    )[0][0]


def test_006m_independent_matched_world(civic_config, aid_config):
    from genesis.engine import available, prepare_turn

    c = civic_config
    assert c.assignments == aid_config.assignments
    m = island(c)
    l = island(aid_config)
    assert not m.atlas["civic"]["groups"]
    assert m.model_copy(deep=True).agents == l.agents
    for w, config in [(m, c), (l, aid_config)]:
        w.tick = 1
        ctx = prepare_turn(w, config, "a062")
        assert ("polity" in ctx) == (w is m)
        assert "declare_war" not in str(available(ctx))
    assert "civic" not in l.atlas
    assert matched(History(l=aid_config, m=c), "l", "m", 5)["civic_pair"]


def council_pair(c):
    from genesis import civic

    w = island(c)
    for base in (1, 21):
        founder = f"a{base:03}"
        assert (
            act_i(
                w,
                c,
                1,
                founder,
                "found",
                title="Place " + founder,
                kind="council",
                rule="majority",
            )["outcome"]
            == "accepted"
        )
        assert (
            act_i(w, c, 5, f"a{base + 1:03}", "enlist", organization=founder)["outcome"]
            == "accepted"
        )
    civic.sync(w)
    return w


def pass_policy(w, c, g, verb, **args):
    s = w.atlas["civic"]
    one, two = s["groups"][g]["members"][:2]
    h = w.tick + 4
    result = act_i(w, c, h, one, verb, **args)
    assert result["outcome"] == "accepted", result
    target = s["groups"][g]["ballot"]["id"]
    assert act_i(w, c, h + 4, two, "vote_yes", target=target)["outcome"] == "accepted"
    assert s["groups"][g]["ballot"] is None


def test_006m_customs_economy_and_votes(civic_config):
    from genesis import civic

    c = civic_config
    w = council_pair(c)
    g = "a001"
    s = w.atlas["civic"]
    group = s["groups"][g]
    assert not group["known"]
    assert act_i(w, c, 9, g, "declare_war", target="a021")["outcome"] != "accepted"
    assert act_i(w, c, 13, g, "specialize", resource="water")["outcome"] == "accepted"
    target = group["ballot"]["id"]
    assert act_i(w, c, 13, "a002", "vote_yes", target=target)["outcome"] != "accepted"
    assert act_i(w, c, 17, g, "vote_yes", target=target)["outcome"] != "accepted"
    assert act_i(w, c, 17, "a002", "vote_no", target=target)["outcome"] == "accepted"
    assert not group["specialty"]
    pass_policy(w, c, g, "specialize", resource="food")
    w.agents[g].inventory["wood"] = 1
    assert act_i(w, c, w.tick + 4, g, "claim_site")["outcome"] == "accepted"
    assert civic.bonus(w, g, "food") == 1 and not civic.bonus(w, "a003", "food")
    stock = w.sites[group["seat"]].stock
    stock["food"] = 10
    assert (
        act_i(w, c, w.tick + 4, g, "gather_food")["harvest"] == 4 and stock["food"] == 6
    )
    pass_policy(
        w, c, g, "adopt_custom", title="Lanterns", message="Remember those at sea"
    )
    w.atlas["births"]["a003"] = {"parents": [g], "hour": w.tick}
    w.agents["a003"].age = 8
    civic.sync(w)
    pass_policy(w, c, g, "adopt_custom", title="Shells", message="Trade shells at dawn")
    civic.sync(w)
    assert [n["title"] for n in s["heritage"]["a003"]] == ["Lanterns", "Shells"]
    assert not civic.home(s, "a003")


def test_006m_physical_trade_and_war(civic_config):
    from genesis import civic

    c = civic_config
    w = council_pair(c)
    s = w.atlas["civic"]
    g, h = "a001", "a021"
    a, b = s["groups"][g], s["groups"][h]
    w.agents[g].location = b["seat"]
    civic.sync(w)
    assert h not in a["known"] and g in b["known"]
    w.agents[g].location = a["seat"]
    civic.sync(w)
    pass_policy(w, c, g, "appoint_envoy", target=g)
    pass_policy(w, c, g, "seek_trade", target=h, resource="food", requested="water")
    assert (
        act_i(w, c, w.tick + 4, g, "deliver_terms", target=h)["outcome"] != "accepted"
    )
    assert act_i(w, c, w.tick + 4, h, "ratify_terms", target=g)["outcome"] != "accepted"
    w.agents[g].location = b["seat"]
    assert (
        act_i(w, c, w.tick + 4, g, "deliver_terms", target=h)["outcome"] == "accepted"
    )
    assert not s["relations"]
    pass_policy(w, c, h, "ratify_terms", target=g)
    treasury = w.organizations[h].treasury
    inv = w.agents[g].inventory
    assert act_i(w, c, w.tick + 4, g, "treaty_trade", target=h)["outcome"] != "accepted"
    treasury["water"] = 1
    assert act_i(w, c, w.tick + 4, g, "treaty_trade", target=h)["outcome"] == "accepted"
    assert (inv["water"], inv["food"], treasury["water"], treasury["food"]) == (
        3,
        1,
        0,
        1,
    )
    w.agents[h].inventory["wood"] = 1
    assert act_i(w, c, w.tick + 4, h, "claim_site")["outcome"] == "accepted"
    assert act_i(w, c, w.tick + 4, g, "join_guard")["outcome"] == "accepted"
    assert act_i(w, c, w.tick + 4, g, "press_claim", target=h)["outcome"] != "accepted"
    w.agents[g].location = a["seat"]
    pass_policy(w, c, g, "declare_war", target=h)
    assert s["relations"][civic.pair(g, h)] == {"war": True}
    assert any(n["kind"] == "betrayal" for n in a["archive"])
    assert act_i(w, c, w.tick + 4, g, "press_claim", target=h)["outcome"] != "accepted"
    w.agents[g].location = b["seat"]
    assert act_i(w, c, w.tick + 4, h, "join_guard")["outcome"] == "accepted"
    e = act_i(w, c, w.tick + 4, g, "press_claim", target=h)
    assert e["outcome"] == "accepted" and e["conflict"]["loser"] in [g, h]
    assert inv["food"] == 0
    assert s["lands"][b["seat"]] == e["conflict"]["winner"]


def test_006m_envoy_peace_alliances_and_expiry(civic_config):
    from genesis import archipelago, civic

    c = civic_config
    w = council_pair(c)
    s = w.atlas["civic"]
    g, h = "a001", "a021"
    a, b = s["groups"][g], s["groups"][h]
    w.agents[g].location = b["seat"]
    civic.sync(w)
    w.agents[g].location = a["seat"]
    civic.sync(w)
    pass_policy(w, c, g, "appoint_envoy", target=g)

    def treaty(verb):
        pass_policy(w, c, g, verb, target=h)
        w.agents[g].location = b["seat"]
        assert (
            act_i(w, c, w.tick + 4, g, "deliver_terms", target=h)["outcome"]
            == "accepted"
        )
        pass_policy(w, c, h, "ratify_terms", target=g)
        w.agents[g].location = a["seat"]

    treaty("seek_alliance")
    key = civic.pair(g, h)
    assert s["relations"][key]["alliance"]
    pass_policy(w, c, g, "declare_war", target=h)
    assert not s["relations"][key].get("alliance")
    treaty("seek_peace")
    assert s["relations"][key] == {"peace": True}
    pass_policy(w, c, g, "seek_trade", target=h, resource="food", requested="wood")
    w.tick += 120
    civic.sync(w)
    assert not a["offers"] and "trade" not in s["relations"][key]
    act_i(w, c, w.tick + 4, g, "declare_war", target=h)
    assert a["ballot"]
    archipelago.death(w, g, "dehydration")
    assert not a["ballot"] and not a["envoy"] and g not in a["members"]
    archipelago.death(w, "a002", "dehydration")
    assert g not in s["groups"] and key not in s["relations"]


def test_006m_replay_council_decisions(civic_config):
    from typing import get_args

    from genesis import civic
    from genesis.replay import Recorded
    from genesis.world import World

    assert set(get_args(civic.Verb)) == set(civic.ARGS)

    class Local:
        def decide(self, ctx, schema):
            k = ctx["id"]
            hour = ctx["hour"]
            q = {"action": "catch_fish", "summary": "Catch fish"}
            if k == "a001" and hour == 1:
                q.update(action="found", kind="council", title="Tides", rule="majority")
            if k == "a002" and hour == 5:
                q.update(action="enlist", organization="a001")
            if k == "a001" and hour == 9:
                q.update(
                    action="adopt_custom", title="New moon", message="Meet by the waves"
                )
            if k == "a002" and hour == 13:
                q.update(action="vote_yes", target=ctx["polity"]["ballot"]["id"])
            if q["action"] != "catch_fish":
                assert any(
                    v["properties"]["action"]["enum"] == [q["action"]]
                    for v in schema["anyOf"]
                )
            return json.dumps(q), {"input_tokens": 1, "output_tokens": 1}

    w = island(civic_config)
    for _ in range(13):
        nxt, events = advance(w, civic_config, Local())
        restored = World.model_validate(
            json.loads(json.dumps(w.model_dump(mode="json"), sort_keys=True))
        )
        assert advance(restored, civic_config, Recorded(events)) == (nxt, events)
        w = nxt
    assert w.atlas["civic"]["groups"]["a001"]["custom"]["title"] == "New moon"


@pytest.fixture
def legacy_config(config):
    from pathlib import Path

    saved = Path(__file__).resolve().parents[1] / "experiments/studies/006N.json"
    req = studies.Study.model_validate_json(saved.read_text())
    return studies.compile_study(
        req.model_copy(update={"reviewed_versions": None}), server.BASE
    )[0][0]


def test_006n_matched_and_local(legacy_config, civic_config):
    from genesis import kinship
    from genesis.engine import available, prepare_turn

    c = legacy_config
    w = island(c)
    m = island(civic_config)
    assert c.assignments == civic_config.assignments and w.agents == m.agents
    assert matched(History(m=civic_config, n=c), "m", "n", 5)["legacy_pair"]
    a, b = "a001", "a002"
    w.tick = m.tick = 1
    initial = prepare_turn(w, c, a)
    assert initial["family"]["community"]["people_here"] == 20
    assert "ask_family" in str(available(initial))
    assert "ask_family" not in str(available(prepare_turn(m, civic_config, a)))
    assert "continuity" not in m.atlas
    kinship.bond(w, a, b, 40)
    w.agents["a003"].location = w.sites[w.agents[a].location].routes[0]
    w.atlas["deaths"]["a099"] = 1
    later = prepare_turn(w, c, a)
    assert later["family"]["community"] == {
        "people_here": 19,
        "most_seen_here": 20,
        "known_deaths": 0,
        "children_here": 0,
    }
    assert later["family"]["attraction"][b] > 0
    assert not w.agents[a].pacts
    w.agents[b].location = w.agents["a003"].location
    away = prepare_turn(w, c, a)
    assert away["family"]["away_since_last_visit"] == {b: w.agents[b].name}
    assert away["family"]["community"]["known_deaths"] == 0
    w.atlas["agency"][a]["losses"].append("a003")
    after = prepare_turn(w, c, a)
    assert (
        after["personal"]["motivation_now"]["fear_of_extinction"]
        > later["personal"]["motivation_now"]["fear_of_extinction"]
    )
    assert (
        after["personal"]["motivation_now"]["legacy"]
        >= later["personal"]["motivation_now"]["legacy"]
    )
    pref = w.atlas["generations"]["relationships"][a]["preferences"]
    pref["children"] = 90

    def motivation(age):
        w.agents[a].age = age
        return prepare_turn(w, c, a)["personal"]["motivation_now"]["family"]

    assert motivation(18) < motivation(30) > motivation(65)
    pref["children"] = 0
    assert motivation(30) == 0


def test_006n_conversation_and_birth(legacy_config):
    from genesis.replay import Recorded

    c = legacy_config
    w = island(c)
    a, b = "a001", "a002"
    script = FamilyScript(
        c,
        {
            (1, b): {"action": "catch_fish"},
            (1, a): {
                "action": "say",
                "target": b,
                "message": "Would you like to start a family?",
                "intent": "ask_family",
            },
            (2, b): {
                "action": "say",
                "target": a,
                "message": "Yes, let us share care.",
                "intent": "accept_family",
            },
            (5, a): {"action": "parent", "target": b},
        },
    )
    for hour in range(1, 6):
        prev = w
        w, events = advance(w, c, script)
        assert advance(prev, c, Recorded(events)) == (w, events)
        if hour == 1:
            assert not w.agents[b].pacts and w.agents[b].invitations[a].pact == "family"
        if hour == 2:
            assert "family" in w.agents[a].pacts[b]
            assert any(
                e.get("relationship_change", {}).get("action") == "agree"
                for e in events
            )
        if hour < 5:
            assert not w.atlas["births"]
    assert len(w.atlas["births"]) == 1


def test_006n_limits(legacy_config):
    c = legacy_config
    w = island(c)
    a, b = "a001", "a002"

    def say(t, x, y, intent, **kw):
        return act_i(
            w, c, t, x, "say", target=y, intent=intent, message="Let's talk.", **kw
        )["outcome"]

    assert say(1, a, b, "ask_family", audience=["a003"]) != "accepted"
    assert say(1, a, b, "ask_romance") == "accepted"
    assert say(5, b, a, "accept_family") != "accepted"
    assert say(5, b, a, "accept_romance") == "accepted"
    assert act_i(w, c, 9, a, "parent", target=b)["outcome"] != "accepted"
    assert say(13, a, b, "ask_family") == "accepted"
    assert say(17, b, a, "decline_family") == "accepted"
    assert "family" not in w.agents[b].pacts[a]
    assert say(21, b, a, "accept_family") != "accepted"
    w.agents[b].age = 17
    assert say(25, a, b, "ask_family") != "accepted"
    w.agents[b].age = 20
    w.atlas["births"][b] = {"parents": [a, "a003"], "hour": 0}
    assert say(29, a, b, "ask_family") != "accepted"
    assert (
        act_i(w, c, 33, a, "invite", target=b, pact="family", title="Care")["outcome"]
        != "accepted"
    )
