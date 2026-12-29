from copy import deepcopy

import pytest

from genesis.periods import generate


class History:
    def __init__(self, latest, events=None, skip=None):
        self.latest = latest
        self.events = events or {}
        self.skip = skip
        self.visited = []
        self.cutoff = None

    def load(self, run_id):
        return {}, {"tick": self.latest}

    def history(self, run_id, through, *, compact=False):
        assert compact
        self.cutoff = through
        for tick in range(through + 1):
            if tick == self.skip:
                continue
            self.visited.append(tick)
            yield tick, {"tick": tick}, self.events.get(tick, [])


def event(tick, action, source="model", outcome="accepted", **extra):
    return {
        "actor": "a002",
        "tick": tick,
        "proposal": {
            "action": action,
            "summary": "private message",
            "organization": "a001",
        },
        "source": source,
        "outcome": outcome,
        **extra,
    }


@pytest.mark.parametrize("days", [0, -1, 2, 14, 1.0, True])
def test_invalid_period(days):
    with pytest.raises(ValueError):
        list(generate(History(720), "r", days))


@pytest.mark.parametrize("days", [1, 7])
def test_streaming_cutoff_and_comparison(days):
    length = days * 24
    events = {
        1: [event(1, "say")],
        length: [event(length, "say")],
        length + 1: [event(length + 1, "work")],
        2 * length: [event(2 * length, "say")],
        2 * length + 1: [event(2 * length + 1, "buy")],
    }
    original = deepcopy(events)
    db = History(2 * length + 5, events)
    it = generate(db, "r", days)
    first = next(it)
    assert db.visited[-1] == length and db.cutoff == 2 * length
    assert ("# Day 1" if days == 1 else "# Week 1") in first
    assert "| Messages | 2 | — | — |" in first
    second = next(it)
    assert "| Messages | 1 | 2 | -1 |" in second
    assert "| Jobs completed | 1 | 0 | +1 |" in second
    assert "| Sales settled | 0 | 0 | +0 |" in second
    assert "50.0% of decisions versus 100.0%" in second
    assert f"tick `{length + 1}`, actor `a002`" in second
    assert not list(it)
    assert events == original and [first, second] == list(
        generate(History(db.latest, events), "r", days)
    )


def test_resolution_requires_closing_event():
    motion = {"rule": "elect", "target": "a003"}
    before = {"motion": motion}
    after = {"motion": None, "leader": "a003"}
    db = History(
        24,
        {
            1: [
                event(
                    1, "support", organization_before=before, organization_after=before
                )
            ],
            2: [
                event(
                    2, "support", organization_before=before, organization_after=after
                )
            ],
            3: [
                event(3, "oppose", organization_before=before, organization_after=after)
            ],
            4: [
                event(4, "resign", organization_before=before, organization_after=None)
            ],
            5: [
                event(
                    5,
                    "motion_expired",
                    "governance",
                    "expired",
                    organization_before=before,
                )
            ],
            6: [
                event(
                    6,
                    "support",
                    outcome="ineligible_ballot",
                    organization_before=before,
                    organization_after=after,
                )
            ],
        },
    )
    (text,) = generate(db, "trial", 1)
    assert "| Elections won | 1 |" in text
    for result in ("adopted", "defeated", "canceled", "expired"):
        assert f"| Motions {result} | 1 |" in text
    assert (
        "Organization `a001` · `elect` adopted · target `a003` (tick `2`, actor `a002`)"
        in text
    )
    assert "## Hypotheses" in text and "voting threshold" in text


def test_market_and_provider_events_have_separate_provenance():
    db = History(
        24,
        {
            1: [
                event(
                    1,
                    "buy",
                    usage={"model": "local", "input_tokens": 30, "output_tokens": 5},
                )
            ],
            2: [
                event(
                    2,
                    "buy",
                    outcome="insufficient_inventory",
                    usage={"model": "local", "input_tokens": 20},
                )
            ],
            3: [event(3, "default", "market", "applied")],
            4: [event(4, "expire", "market", "applied")],
            5: [event(5, "gather", "routine")],
            6: [event(6, None, outcome="provider_error")],
            7: [event(7, "set_stock", "researcher", "applied")],
        },
    )
    (text,) = generate(db, "<bad>\n# markdown", 1)
    assert (
        "private message" not in text
        and "<bad>" not in text
        and "\n# markdown" not in text
    )
    assert "Reported input 50 · Reported output 5 · Incomplete records 1" in text
    for key, value in [
        ("Model calls", 3),
        ("Decisions", 4),
        ("Accepted actions", 2),
        ("Rejections", 1),
        ("Sales settled", 1),
        ("Loan defaults", 1),
        ("Listings expired", 1),
        ("Provider errors", 1),
        ("Researcher interventions", 1),
    ]:
        assert f"| {key} | {value} |" in text


def test_no_implicit_partial_window_or_unobserved_events():
    db = History(167)
    assert list(generate(db, "r", 7)) == [] and db.cutoff is None
    (empty,) = generate(History(24), "r", 1)
    assert "No model calls recorded" in empty and "No event-based hypothesis" in empty
    for broken in (
        History(24, skip=10),
        History(24, skip=24),
        History(24, {3: [event(5, "say")]}),
    ):
        with pytest.raises(RuntimeError):
            list(generate(broken, "r", 1))
