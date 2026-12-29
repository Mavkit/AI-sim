import csv
import io
import json

import pytest

from genesis.report import csv_events, json_export, markdown, metrics


def action(tick, name, outcome="accepted", **extras):
    return {
        "actor": "a001",
        "tick": tick,
        "outcome": outcome,
        "proposal": {"action": name},
        **extras,
    }


def test_aggregate_transitions_and_balances():
    built = {"built_at": 3}
    state = {
        "tick": 10,
        "commons": {"forest": built, "beach": {"built_at": None}},
        "agents": {"a": {"inventory": {"wood": 0}}, "b": {"inventory": {"food": 2}}},
    }
    events = [
        action(
            1,
            "say",
            relationship={"after": "friendship"},
            usage={"input_tokens": 20, "output_tokens": 4},
        ),
        action(2, "propose"),
        action(3, "join", institution_after=built),
        action(4, "join", institution_before=built, institution_after=built),
        action(5, "accept", "trade_unavailable"),
        action(6, "accept"),
        action(7, "consume"),
        action(8, "gather", source="routine"),
        action(9, "offer", "provider_error", budget_tokens=4096, proposal=None),
        action(10, "give", source="researcher"),
    ]
    m = metrics(state, events)
    assert m["inventory_gini"] == 0.5 and m["inventory_units"] == 2
    assert m["social_actions"] == 2 and m["trades"] == m["relationship_changes"] == 1
    assert m["active_institutions"] == m["institutions_built"] == m["consumptions"] == 1
    assert m["accepted"] == 7 and m["rejected"] == m["provider_errors"] == 1
    assert m["model_calls"] == 8 and m["input_tokens"] == 20 and m["output_tokens"] == 4
    assert m["budget_tokens"] == 4096 and m["incomplete_usage"] == 7
    report = markdown("trial", {}, state, events)
    assert "Completed trades · 1 (tick `6`, actor `a001`)" in report
    assert "Storehouses established · 1 (tick `3`, actor `a001`)" in report


def test_empty_report_and_zero_gini():
    state = {"tick": 0}
    assert metrics(state, [])["inventory_gini"] == 0
    report = markdown("id", {}, state, [])
    assert "0 decisions" in report and "First decision" not in report
    assert "No hypothesis supplied" in report
    assert (
        report.index("Observed facts")
        < report.index("Interpretation")
        < report.index("Hypotheses")
    )
    assert len(csv_events([]).splitlines()) == 1


@pytest.mark.parametrize("text", ['=one,"two"', "+1", "@xyz", " -3", "\t\r\n=1", "＝1"])
def test_csv_sanitizes_cells_while_json_retains_evidence(text):
    event = action(1, "say")
    event["proposal"]["message"] = text
    events = [
        event,
        action(2, "accept", exchange={"resource": "food", "requested": "wood"}),
    ]
    result = list(csv.DictReader(io.StringIO(csv_events(events))))
    assert len(result) == 2 and result[0]["message"].startswith("'")
    assert result[1]["resource"] == "food" and result[1]["requested"] == "wood"
    assert (
        json.loads(json_export("x", {}, {"tick": 2}, events))["events"][0]["proposal"][
            "message"
        ]
        == text
    )


def test_report_does_not_execute_or_quote_agent_content():
    config = {"experiment": {"name": "`\n# Untrusted\n<script>", "hypothesis": "<img>"}}
    event = action(1, "offer")
    event["proposal"]["summary"] = "private-agent-text"
    text = markdown("example", config, {"tick": 1}, [event])
    assert (
        "\n# Untrusted" not in text
        and "<" not in text
        and "private-agent-text" not in text
    )
    assert "fraction of offers accepted" in text and "actor `a001`" in text
