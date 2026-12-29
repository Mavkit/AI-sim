from collections import Counter
from pathlib import Path

import pytest

from genesis.engine import advance
from genesis.world import Experiment, World, island, perceive


class Rest:
    def decide(self, context, schema):
        return '{"action":"rest","summary":"Wait"}', {
            "input_tokens": 1,
            "output_tokens": 1,
        }


def template(name: str) -> Experiment:
    return Experiment.model_validate_json(Path(f"experiments/{name}.json").read_text())


def reachable(world: World, origin: str) -> set[str]:
    visited = set()
    stack = [origin]
    while stack:
        current = stack.pop()
        if current not in visited:
            visited.add(current)
            stack.extend(world.sites[current].routes)
    return visited


@pytest.mark.parametrize(
    ("name", "population"),
    [
        ("smallville", 25),
        ("mars", 8),
        ("corporation", 10),
        ("tribes", 12),
        ("challenge", 12),
    ],
)
def test_template_starts_with_declared_adults(name, population):
    config = template(name)
    state = island(config)
    assert len(state.agents) == population
    assert set(state.agents) == set(config.placements) == set(config.endowments)
    for key, agent in state.agents.items():
        assert agent.age >= 18 and agent.location == config.placements[key]
        assert agent.inventory == config.endowments[key]
        assert agent.background == config.profiles[key].background
        assert not agent.contacts and not agent.bonds and not agent.memories
    if name != "tribes":
        assert all(reachable(state, site) == set(state.sites) for site in state.sites)
    assert World.model_validate_json(state.model_dump_json()) == state
    next_state, events = advance(state, config, Rest())
    assert next_state.tick == 1 and len(events) == population
    assert all(e["outcome"] == "accepted" for e in events)


@pytest.mark.parametrize(("name", "count"), [("smallville", 2), ("corporation", 1)])
def test_existing_economies_are_explicit_and_funded(name, count):
    config = template(name)
    state = island(config)
    assert len(state.organizations) == len(config.enterprises) == count
    for seed in config.enterprises:
        org = state.organizations[seed.founder]
        assert org.ratified_at == 0 and org.kind == "enterprise"
        assert org.leader == seed.leader and set(org.members) == set(seed.members)
        assert org.treasury == seed.treasury and all(
            v > 0 for v in org.treasury.values()
        )
        assert all(state.agents[k].location == org.location for k in org.members)
        org.treasury["wood"] -= 1
        assert org.treasury != seed.treasury


def test_tribes_stay_isolated_until_crossing_opens():
    config = template("tribes")
    state = island(config)
    (link,) = config.connections
    west = reachable(state, link.left)
    east = reachable(state, link.right)
    assert west.isdisjoint(east) and west | east == set(state.sites)
    assert Counter(a.location in west for a in state.agents.values()) == {
        True: 6,
        False: 6,
    }
    assert (
        state.agents["a001"].inventory["food"] > state.agents["a007"].inventory["food"]
    )
    for _ in range(link.tick - 1):
        state, _ = advance(state, config, Rest())
        assert (
            reachable(state, link.left) == west and reachable(state, link.right) == east
        )
    assert link.right not in perceive(state, "a005")["site"]["routes"]
    state, events = advance(state, config, Rest())
    assert state.tick == link.tick
    assert (
        reachable(state, link.left) == reachable(state, link.right) == set(state.sites)
    )
    assert link.right in perceive(state, "a005")["site"]["routes"]
    assert link.left in perceive(state, "a011")["site"]["routes"]
    (opening,) = [e for e in events if e["source"] == "researcher"]
    assert opening["tick"] == link.tick and opening["location"] == link.left
    assert opening["proposal"]["action"] == "open_route"
    assert opening["proposal"]["target"] == link.right
    assert link.right not in config.sites[link.left].routes


def test_mars_water_stock_changes_are_auditable():
    config = template("mars")
    state = island(config)
    for change in config.interventions:
        while state.tick < change.tick:
            state, events = advance(state, config, Rest())
        assert state.sites[change.location].stock[change.resource] == change.quantity
        assert any(
            e["source"] == "researcher" and e["after"] == change.quantity
            for e in events
        )


def test_matched_challenge_allows_different_models_without_shared_state():
    first = template("challenge")
    second = first.model_copy(update={"model": "llama3.2:1b"})
    assert (
        first.model != second.model and not first.assignments and not second.assignments
    )
    a, b = island(first), island(second)
    assert a == b and not a.organizations
    a.agents["a001"].inventory["food"] -= 1
    a.sites["forest"].stock["wood"] -= 1
    assert b == island(first) and a != b


def test_challenge_routes_every_actor_to_the_selected_provider(monkeypatch):
    from genesis import __main__ as cli

    class Local(Rest):
        def __init__(self, model, timeout, endpoint):
            self.model = model

    monkeypatch.setattr(cli, "Ollama", Local)
    baseline = template("challenge")
    actors = []
    for name in ("llama3.2:1b", "qwen2.5:3b"):
        config = baseline.model_copy(update={"model": name})
        state = island(config)
        _, events = advance(state, config, cli.LocalModels(config))
        assert {e["usage"]["model"] for e in events} == {name}
        actors.append([e["actor"] for e in events])
    assert len(actors[0]) == baseline.population
    assert actors[0] == actors[1]


def test_menu_is_optional_and_uses_only_available_actions():
    import json

    from genesis.engine import available
    from genesis.gateway import SYSTEM_PROMPT, build_messages

    context = {**perceive(island(template("island")), "a001"), "reflect": False}
    schema = available(context)
    assert build_messages(context, schema)[0]["content"] == SYSTEM_PROMPT
    menu = {**context, "decision_style": "menu"}
    message = json.loads(build_messages(menu, schema)[1]["content"])
    assert set(message["z_task"]["legal_verbs"]) == {
        v["properties"]["action"]["enum"][0] for v in schema["anyOf"]
    }
    assert "found" not in message["z_task"]["legal_verbs"]
    assert "needs_scale" in menu and "z_task" not in menu
    context = {**perceive(island(template("mars")), "a001"), "reflect": False}
    assert "island" not in build_messages(context, available(context))[0]["content"]


def test_invalid_seeds_and_links():
    data = template("corporation").model_dump()
    firm = data["enterprises"][0]
    for override in [
        {"institutions": False},
        {"enterprises": [firm, firm]},
        {"placements": {}},
        {"endowments": {"a999": {}}},
        {"enterprises": [{**firm, "leader": "a099"}]},
    ]:
        with pytest.raises(ValueError):
            Experiment.model_validate({**data, **override})
    data = template("tribes").model_dump()
    with pytest.raises(ValueError):
        Experiment.model_validate({**data, "connections": data["connections"] * 2})
