"""Pure observer projections of a checkpoint and its ordered audit events."""

import csv
import io
import json
import unicodedata
from collections import Counter
from collections.abc import Iterable


def _gini(values: list[int]) -> float:
    n = len(values)
    denominator = n * sum(values)
    if not denominator:
        return 0.0
    return (
        sum((2 * i - n - 1) * v for i, v in enumerate(sorted(values), 1)) / denominator
    )


def _built(event: dict) -> bool:
    return (event.get("institution_before") or {}).get("built_at") is None and (
        event.get("institution_after") or {}
    ).get("built_at") is not None


def metrics(state: dict, events: Iterable[dict]) -> dict[str, int | float]:
    agents = {
        k: v
        for k, v in state.get("agents", {}).items()
        if k not in state.get("atlas", {}).get("deaths", {})
    }
    units = [sum(agent["inventory"].values()) for agent in agents.values()]
    actions: Counter[str] = Counter()
    counts: Counter[str] = Counter()
    for event in events:
        if event.get("source") == "researcher":
            counts["interventions"] += 1
        if (
            event.get("source") == "market"
            and (event.get("proposal") or {}).get("action") == "default"
        ):
            counts["defaults"] += 1
        if event.get("source") == "conversation" and event["outcome"] == "accepted":
            actions["say"] += 1
        if event.get("source", "model") not in ("model", "routine"):
            continue
        counts["decisions"] += 1
        usage = event.get("usage") or {}
        if event.get("source", "model") == "model":
            counts["model_calls"] += 1
            for key in ("input_tokens", "output_tokens"):
                counts[key] += usage.get(key) or 0
            if usage.get("input_tokens") is None or usage.get("output_tokens") is None:
                counts["incomplete_usage"] += 1
        counts["budget_tokens"] += event.get("budget_tokens", 0)
        if event["outcome"] == "provider_error":
            counts["provider_errors"] += 1
        elif event["outcome"] != "accepted":
            counts["rejected"] += 1
        else:
            counts["accepted"] += 1
            actions[event["proposal"]["action"]] += 1
            if event["proposal"]["action"] == "fulfill":
                actions[
                    {"hire": "work", "vend": "buy"}[event["order_before"]["action"]]
                ] += 1
            counts["levies"] += int("levy" in event)
            counts["relationship_changes"] += int(bool(event.get("relationship")))
            counts["institutions_built"] += int(_built(event))

    return {
        "cost_micros": state.get("cost_micros", 0),
        "interventions": counts["interventions"],
        "organizations": sum(
            o.get("ratified_at") is not None
            for o in state.get("organizations", {}).values()
        ),
        "treasury_units": sum(
            sum(o["treasury"].values()) for o in state.get("organizations", {}).values()
        ),
        "sales": actions["buy"],
        "jobs": actions["work"],
        "loans": actions["borrow"],
        "repayments": actions["repay"],
        "defaults": counts["defaults"],
        "escrow_units": len(state.get("contracts", {})) + len(state.get("orders", {})),
        "motions": actions["motion"],
        "votes": actions["support"] + actions["oppose"],
        "disbursements": actions["disburse"],
        "levies": counts["levies"],
        "tick": state["tick"],
        "population": len(agents),
        "inventory_units": sum(units),
        "inventory_gini": _gini(units),
        "resources": sum(
            sum(site["stock"].values()) for site in state.get("sites", {}).values()
        ),
        "active_institutions": sum(
            c.get("built_at") is not None for c in state.get("commons", {}).values()
        ),
        **{
            key: counts[key]
            for key in (
                "decisions",
                "accepted",
                "rejected",
                "provider_errors",
                "relationship_changes",
                "institutions_built",
                "model_calls",
                "input_tokens",
                "output_tokens",
                "incomplete_usage",
                "budget_tokens",
            )
        },
        "social_actions": sum(
            actions[a] for a in ("give", "say", "offer", "accept", "decline")
        ),
        "messages": actions["say"],
        "gifts": actions["give"],
        "offers": actions["offer"],
        "trades": actions["accept"],
        "consumptions": actions["consume"],
        "proposals": actions["propose"],
    }


def json_export(run_id: str, config: dict, state: dict, events: list[dict]) -> str:
    return json.dumps(
        {"id": run_id, "config": config, "state": state, "events": events},
        ensure_ascii=False,
        allow_nan=False,
        sort_keys=True,
    )


def _cell(value: object) -> object:
    if not isinstance(value, str):
        return value
    clean = "".join(c if c.isprintable() else " " for c in value)
    if unicodedata.normalize("NFKC", clean).lstrip().startswith(("=", "+", "-", "@")):
        return "'" + clean
    return clean


def csv_events(events: list[dict], *, shared: bool = False, header: bool = True) -> str:
    output = io.StringIO(newline="")
    writer = csv.writer(output, quoting=csv.QUOTE_ALL)
    base = (
        "tick",
        "actor",
        "location",
        "source",
        "trigger",
        "outcome",
        "budget_tokens",
    )
    action = ("action", "target", "resource", "requested", "message", "summary")
    usage = ("model", "attempts", "input_tokens", "output_tokens", "latency_ms")
    governance = ("organization", "kind", "title", "rule")
    extra = (
        (
            "origin",
            "project",
            "stage",
            "artifact",
            "learned_from",
            "first_contact",
            "contact_response",
            "birth",
            "control",
        )
        if shared or any("origin" in e for e in events)
        else ()
    )
    if header:
        writer.writerow(
            (
                *base,
                *action,
                *usage,
                *governance,
                "levy_recipient",
                "levy_units",
                *extra,
            )
        )
    for event in events:
        proposal = event.get("proposal") or {}
        exchange = (
            event.get("exchange")
            or event.get("contract_before")
            or event.get("order_before")
            or {}
        )
        row = [event.get(k) for k in base]
        row.extend(exchange.get(k, proposal.get(k)) for k in action)
        row.extend((event.get("usage") or {}).get(k) for k in usage)
        row.extend(proposal.get(k) for k in governance)
        levy = event.get("levy", {})
        row.extend([levy.get("organization"), levy.get("units")])
        row.extend(event.get(key) for key in extra)
        writer.writerow(map(_cell, row))
    return output.getvalue()


def _code(value: object) -> str:
    text = "".join(c if c.isprintable() and c not in "`<>" else " " for c in str(value))
    return "`" + (text.strip() or "unspecified") + "`"


def _cite(event: dict) -> str:
    return f"(tick {_code(event['tick'])}, actor {_code(event['actor'])})"


def markdown(run_id: str, config: dict, state: dict, events: Iterable[dict]) -> str:
    experiment = config.get("experiment", config)
    examples = {}
    changes = []
    citations = {}

    def observe():
        for event in events:
            yield event
            if event.get("source") == "researcher" and "before" in event:
                changes.append(
                    f"Researcher intervention {_cite(event)} · {_code(event['location'])} {_code(event['proposal']['resource'])} from {event['before']} to {event['after']}."
                )
            if (
                event.get("source") == "market"
                and event["proposal"]["action"] == "default"
            ):
                examples.setdefault("default", event)
            if event.get("origin") and event["outcome"] == "accepted":
                action = event["proposal"]["action"]
                if action in (
                    "design",
                    "travel",
                    "settle",
                    "teach",
                    "contest",
                    "parent",
                    "death",
                    "cultivate",
                    "enlist",
                ) or event.get("stage") in ("validated", "failed", "adopted"):
                    category = event.get("stage") or action
                    citations.setdefault((event["origin"], category), _cite(event))
            if event.get("source", "model") not in ("model", "routine"):
                continue
            examples.setdefault("first", event)
            if event["outcome"] == "accepted":
                examples.setdefault(event["proposal"]["action"], event)
                if event["proposal"]["action"] == "fulfill":
                    examples.setdefault(
                        {"hire": "work", "vend": "buy"}[
                            event["order_before"]["action"]
                        ],
                        event,
                    )
                if event["proposal"]["action"] in {"support", "oppose"}:
                    examples.setdefault("ballot", event)
                if event.get("levy"):
                    examples.setdefault("levy_collected", event)
                if _built(event):
                    examples.setdefault("built", event)
                if event.get("relationship"):
                    examples.setdefault("change", event)
            elif event["outcome"] == "provider_error":
                examples.setdefault("error", event)
            else:
                examples.setdefault("rejected", event)

    m = metrics(state, observe())
    lines = [
        "# GENESIS research report",
        "",
        f"Experiment {_code(experiment.get('name', 'unnamed'))} · Run {_code(run_id)}",
        "",
        "## Observed facts",
        "",
        f"Ratified organizations at this checkpoint · {m['organizations']}. Treasury units · {m['treasury_units']}.",
        "",
        f"Checkpoint at hour {m['tick']} contains {m['population']} agents and {m['active_institutions']} active storehouses.",
        f"Personal inventories total {m['inventory_units']} units. Inventory Gini is {m['inventory_gini']:.4f}.",
        "Each item counts equally. This measure excludes common property and ignores differences in value. Empty or all-zero holdings score zero.",
        "",
        f"The supplied log contains {m['decisions']} decisions, including {m['accepted']} accepted actions, {m['rejected']} rejections and {m['provider_errors']} provider errors.",
        f"Of {m['model_calls']} model calls, {m['incomplete_usage']} lack complete token counts. Reported input and output total {m['input_tokens']} and {m['output_tokens']} tokens respectively.",
        "",
    ]
    lines.extend(changes)
    if examples:
        lines.extend(
            ["First recorded example for each nonzero category follows the count.", ""]
        )
        for key, metric, label in (
            ("buy", "sales", "Sales settled"),
            ("work", "jobs", "Harvest jobs completed"),
            ("borrow", "loans", "Loans accepted"),
            ("repay", "repayments", "Loans repaid"),
            ("default", "defaults", "Collateral forfeitures"),
            ("motion", "motions", "Motions"),
            ("ballot", "votes", "Ballots"),
            ("levy_collected", "levies", "Levies collected"),
            ("disburse", "disbursements", "Treasury payments"),
            ("say", "messages", "Messages"),
            ("offer", "offers", "Offers"),
            ("accept", "trades", "Completed trades"),
            ("give", "gifts", "Gifts"),
            ("consume", "consumptions", "Consumptions"),
            ("change", "relationship_changes", "Relationship changes"),
            ("propose", "proposals", "Storehouse proposals"),
            ("built", "institutions_built", "Storehouses established"),
            ("rejected", "rejected", "Rejections"),
            ("error", "provider_errors", "Provider errors"),
        ):
            ref = f" {_cite(examples[key])}" if key in examples else ""
            lines.append(f"- {label} · {m[metric]}{ref}")
        lines.extend(
            [
                "",
                f"First decision {_cite(examples['first'])}",
            ]
        )
    lines.extend(["", "## Interpretation", ""])
    if "accept" in examples:
        lines.append(
            f"An accepted exchange shows a completed transaction. Its participants' motives remain unknown {_cite(examples['accept'])}."
        )
    elif "built" in examples:
        lines.append(
            f"A ratified storehouse indicates shared construction under the experiment rules. Continued cooperation remains uncertain {_cite(examples['built'])}."
        )
    else:
        lines.append("No causal interpretation is offered.")
    lines.extend(["", "## Hypotheses", ""])
    if experiment.get("hypothesis"):
        lines.append(f"Researcher question · {_code(experiment['hypothesis'])}")
    if "offer" in examples:
        lines.append(
            f"Would more frequent local meetings increase the fraction of offers accepted in repeated trials? {_cite(examples['offer'])}"
        )
    elif not experiment.get("hypothesis"):
        lines.append("No hypothesis supplied.")
    lines.extend(
        [
            "",
            "Simulated behavior cannot establish consciousness or subjective experience.",
        ]
    )
    if atlas := state.get("atlas"):
        lines.extend(
            [
                "",
                "## Civilization observations",
                "",
                "Evidence by founding group at hour "
                + str(state["tick"])
                + ". Pretrained knowledge and constrained mechanics limit interpretation.",
            ]
        )
        for civ in sorted(atlas["homes"]):
            members = {k for k, v in atlas["origins"].items() if v == civ}
            projects = Counter(
                p["stage"] for p in atlas["projects"].values() if p["owner"] in members
            )
            lines.append(
                f"- {civ} · living {len(members - atlas['deaths'].keys())} · project stages {_code(dict(projects))}"
            )
        for (civ, kind), ref in sorted(citations.items()):
            lines.append(f"- {civ} · first recorded {_code(kind)} {ref}")
        for pair, contact in sorted(atlas["contacts"].items()):
            lines.append(
                f"- {pair} · first encounter at hour {contact['hour']} between {contact['initiator']} and {contact['witness']}"
            )
    return "\n".join(lines) + "\n"
