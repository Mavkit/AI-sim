from genesis.memory import MAX_EPISODES, MAX_OBSERVATIONS, MAX_RECALL, Memory


def say(tick: int, sender: str, message: str) -> dict:
    return {"hour": tick, "from": sender, "action": "say", "message": message}


def test_direct_observations_do_not_follow_world_changes_or_rumors():
    memory = Memory()
    stock, routes = {"water": 2}, ["forest"]
    memory.observe(1, "spring", stock, routes)
    stock["water"] = 0
    routes.clear()
    memory.record(say(2, "a002", "spring has 99 water"), 40)
    recalled = memory.recall(3, "water", "forest", [], 3)
    site = recalled["observations"][0]
    assert site == {
        "location": "spring",
        "tick": 1,
        "stock": {"water": 2},
        "routes": ["forest"],
    }
    assert recalled["episodes"][0]["source"] == "reported"
    assert recalled["episodes"][0]["sender"] == "a002"
    site["stock"].clear()
    assert memory.observations[0].stock == {"water": 2}
    assert not memory.recall(3, "water", "spring", [], 3)["observations"]
    memory.observe(4, "spring", stock, routes)
    assert len(memory.observations) == 1
    assert memory.observations[0].stock == {"water": 0}
    assert not Memory().episodes and not Memory().observations


def test_goal_recency_visibility_and_urgency_affect_ranking():
    memory = Memory()
    memory.record(say(1, "a001", "look for WOOD"), 0)
    memory.record(say(2, "a002", "gone fishing"), 0)

    def first(goal="", peers=()):
        return memory.recall(3, goal, "forest", list(peers), 1)["episodes"][0]["sender"]

    assert first() == "a002"
    assert first("wood") == first(peers=["a001"]) == "a001"
    urgent = Memory()
    urgent.record(say(1, "a001", "help"), 100)
    urgent.record(say(2, "a002", "hello"), 0)
    assert urgent.recall(3, "", "forest", [], 1)["episodes"][0]["sender"] == "a001"


def test_self_outcomes_are_distinct_and_private_fields_are_omitted():
    memory = Memory()
    action = {
        "action": "give",
        "target": "a002",
        "resource": "food",
        "summary": "private",
        "plan": "private",
    }
    for tick, outcome in enumerate(
        ["insufficient_inventory", "accepted", "accepted"], 1
    ):
        memory.record(
            {"tick": tick, "proposal": action, "outcome": outcome}, 100 - tick
        )
    memory.record({"tick": 4, "proposal": None, "outcome": "invalid_proposal"}, 0)
    memory.record({"private": "ignored"}, 0)
    memory.record(
        {
            "hour": 5,
            "from": "a002",
            "action": "offer",
            "resource": "water",
            "requested": "wood",
        },
        45,
    )
    assert "private" not in memory.model_dump_json()
    failed, success, offer = memory.episodes
    assert failed.outcome == "insufficient_inventory"
    assert success.count == 2 and success.tick == 3 and success.urgency == 98
    assert offer.source == "received" and offer.requested == "wood"
    assert offer.resource == "water"


def test_retention_context_limits_and_restore():
    memory = Memory()
    for tick in range(100):
        memory.observe(tick, f"site{tick}", {"water": tick}, [])
        memory.record(say(tick, "a002", str(tick)), 10)
    assert len(memory.observations) == MAX_OBSERVATIONS
    assert len(memory.episodes) == MAX_EPISODES
    restored = Memory.model_validate_json(memory.model_dump_json())
    for limit in (-1, 0, 1, 3, 100):
        args = (100, "water", "beach", [], limit)
        result = memory.recall(*args)
        assert sum(map(len, result.values())) == max(0, min(limit, MAX_RECALL))
        assert result == restored.recall(*args)
    assert not any(memory.recall(10, "", "beach", [], 5).values())
