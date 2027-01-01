"""Read-only, deterministic observer for complete simulation days and weeks."""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterator
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from .report import _cite, _code

if TYPE_CHECKING:
    from .store import Store


ACTIONS = {
    "hire": "Jobs posted",
    "vend": "Sales posted",
    "retract": "Listings canceled",
    "contribute": "Treasury contributions",
    "disburse": "Treasury disbursements",
    "say": "Messages",
    "accept": "Barter trades",
    "give": "Gifts",
    "post_job": "Jobs posted",
    "list_goods": "Sales posted",
    "lend": "Loans offered",
    "buy": "Sales settled",
    "work": "Jobs completed",
    "borrow": "Loans accepted",
    "repay": "Loans repaid",
    "cancel": "Listings canceled",
    "found": "Charters proposed",
    "motion": "Motions proposed",
    "support": "Supporting ballots",
    "oppose": "Opposing ballots",
}


@dataclass
class _Window:
    counts: Counter[str] = field(default_factory=Counter)
    first: dict[str, str] = field(default_factory=dict)
    models: dict[str, Counter[str]] = field(default_factory=dict)
    resolutions: dict[str, str] = field(default_factory=dict)

    def add(self, label: str, event: dict) -> None:
        self.counts[label] += 1
        if label not in self.first:
            self.first[label] = _cite(event)

    def observe(self, event: dict) -> None:
        source = event.get("source", "model")
        proposal = event.get("proposal") or {}
        action = proposal.get("action")
        if source == "researcher":
            self.add("Researcher interventions", event)
            return
        if source == "enterprise" and action == "order_expired":
            self.add("Listings expired", event)
            return
        if source == "market":
            if action in ("expire", "default") and event["outcome"] == "applied":
                self.add(
                    "Loan defaults" if action == "default" else "Listings expired",
                    event,
                )
            return
        if source == "governance":
            if action == "motion_expired":
                self.resolve(event, "expired")
            elif action == "charter_expired":
                self.add("Charters expired", event)
            return
        if source == "conversation" and event["outcome"] == "accepted":
            self.add("Messages", event)
        if source not in ("routine", "model"):
            return
        self.add("Decisions", event)
        if source == "model":
            self.add("Model calls", event)
            usage = event.get("usage") or {}
            model = usage.get("model") or "unattributed"
            totals = self.models.setdefault(model, Counter())
            totals["calls"] += 1
            if totals["calls"] == 1:
                self.first["model:" + model] = _cite(event)
            for key in ("input_tokens", "output_tokens"):
                totals[key] += usage.get(key) or 0
                if usage.get(key) is not None:
                    label = "Reported " + key.replace("_", " ")
                    self.counts[label] += usage[key]
                    if label not in self.first:
                        self.first[label] = _cite(event)
            if usage.get("input_tokens") is None or usage.get("output_tokens") is None:
                totals["incomplete"] += 1
                self.add("Incomplete token records", event)
        if event["outcome"] != "accepted":
            self.add(
                "Provider errors"
                if event["outcome"] == "provider_error"
                else "Rejections",
                event,
            )
            return
        self.add("Accepted actions", event)
        if action == "fulfill":
            kind = event["order_before"]["action"]
            self.add("Jobs completed" if kind == "hire" else "Sales settled", event)
        if action in ACTIONS:
            self.add(ACTIONS[action], event)
        if event.get("relationship"):
            self.add("Relationship changes", event)
        before = event.get("organization_before") or {}
        after = event.get("organization_after") or {}
        if before.get("ratified_at") is None and after.get("ratified_at") is not None:
            self.add("Organizations ratified", event)
        if before.get("motion") and not after.get("motion"):
            # The engine closes a vote on threshold support or decisive opposition.
            if action in ("support", "oppose") and "organization_after" in event:
                self.resolve(event, "adopted" if action == "support" else "defeated")
            elif action == "resign":
                self.resolve(event, "canceled")

    def resolve(self, event: dict, result: str) -> None:
        self.add("Motions " + result, event)
        motion = (event.get("organization_before") or {}).get("motion") or {}
        rule = motion.get("rule", "unknown")
        org = event["proposal"].get("organization", event["actor"])
        if rule == "elect" and result == "adopted":
            self.add("Elections won", event)
        key = f"{rule} {result}"
        if key not in self.resolutions:
            target = motion.get("target")
            detail = f" · target {_code(target)}" if target else ""
            self.resolutions[key] = (
                f"- Organization {_code(org)} · {_code(rule)} {result}{detail} {_cite(event)}"
            )


def _render(
    run_id: str, days: int, end: int, current: _Window, previous: _Window | None
) -> str:
    length = 24 * days
    label = "Day" if days == 1 else "Week"
    lines = [
        f"# {label} {end // length} · GENESIS",
        "",
        f"Run {_code(run_id)} · ticks {end - length + 1}–{end} inclusive.",
        "Deterministic summary of committed evidence. No model inference was used to write this report.",
        "",
        "## Observed facts",
        "",
    ]
    if previous:
        lines.append(
            f"Previous interval covers ticks {end - 2 * length + 1}–{end - length}."
        )
    else:
        lines.append("No previous complete interval is available.")
    lines.extend(
        [
            "",
            "| Measure | Current | Previous | Change | First current event | First previous event |",
            "| --- | ---: | ---: | ---: | --- | --- |",
        ]
    )
    labels = {
        "Decisions",
        "Model calls",
        "Elections won",
        "Motions adopted",
        "Sales settled",
        "Jobs completed",
        "Loans accepted",
    }
    labels.update(current.first)
    if previous:
        labels.update(previous.first)
    for key in sorted(labels):
        if key.startswith("model:"):
            continue
        n = current.counts[key]
        old = previous.counts[key] if previous else None
        change = f"{n - old:+d}" if old is not None else "—"
        prior_ref = previous.first.get(key, "—") if previous else "—"
        lines.append(
            f"| {key} | {n} | {old if old is not None else '—'} | {change} | {current.first.get(key, '—')} | {prior_ref} |"
        )
    lines.extend(["", "### Reported model usage", ""])
    if not current.models:
        lines.append("No model calls recorded in this interval.")
    elif current.counts["Incomplete token records"]:
        lines.append(
            "Token totals include only reported values. Missing counts leave actual usage uncertain."
        )
        lines.append("")
    for name, counts in sorted(current.models.items()):
        lines.append(
            f"- {_code(name)} · Calls {counts['calls']} · Reported input {counts['input_tokens']} · Reported output {counts['output_tokens']} · Incomplete records {counts['incomplete']} {current.first['model:' + name]}"
        )
    if current.resolutions:
        lines.extend(
            [
                "",
                "### First resolution by rule and outcome",
                "",
                *current.resolutions.values(),
            ]
        )
    lines.extend(["", "## Interpretation", ""])
    if current.counts["Decisions"] == 0:
        lines.append(
            "There are no recorded agent decisions from which to infer a behavioral pattern."
        )
    elif previous and previous.counts["Decisions"]:
        now = current.counts["Messages"] / current.counts["Decisions"]
        old = previous.counts["Messages"] / previous.counts["Decisions"]
        lines.append(
            f"Agents sent messages in {now:.1%} of decisions versus {old:.1%} previously. This ratio alone cannot establish cooperation. Decision samples {current.first['Decisions']} and {previous.first['Decisions']}."
        )
    else:
        lines.append(
            "One interval with recorded decisions gives no evidence of a trend."
        )
    lines.extend(["", "## Hypotheses", ""])
    for metric, question in (
        (
            "Elections won",
            "Would changing the voting threshold alter election outcomes?",
        ),
        ("Loan defaults", "Would a longer repayment window reduce defaults?"),
        ("Jobs completed", "Would lower natural stocks reduce paid harvesting?"),
        (
            "Messages",
            "Would changing the decision interval alter the share of messages?",
        ),
    ):
        if metric in current.first:
            lines.append(
                f"{question} Test in repeated trials. Prompting event {current.first[metric]}."
            )
            break
    else:
        lines.append("No event-based hypothesis proposed.")
    return "\n".join(lines) + "\n"


def generate(db: Store, run_id: str, days: int) -> Iterator[str]:
    """Stream independent non-overlapping reports, excluding unfinished periods."""
    if type(days) is not int or days not in (1, 7):
        raise ValueError("Period must be one or seven days")
    _, latest = db.load(run_id)
    length = days * 24
    cutoff = latest["tick"] // length * length
    if not cutoff:
        return
    expected = 0
    previous = None
    current = _Window()
    for tick, state, events in db.history(run_id, cutoff, compact=True):
        if tick != expected or tick > cutoff or state["tick"] != tick:
            raise RuntimeError("Inconsistent checkpoint history")
        expected += 1
        if tick == 0:
            continue
        for event in events:
            if event["tick"] != tick:
                raise RuntimeError("Event outside checkpoint")
            current.observe(event)
        if tick % length == 0:
            yield _render(run_id, days, tick, current, previous)
            previous, current = current, _Window()
    if expected != cutoff + 1:
        raise RuntimeError("Incomplete checkpoint history")
