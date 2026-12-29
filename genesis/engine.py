"""Authoritative transition rules. A caller commits the returned hour as one unit."""

import json
from random import Random
from typing import Literal, Protocol, Self, get_args

from pydantic import Field, ValidationError, model_validator

from . import archipelago, commons, enterprise, governance, market, social
from .gateway import GatewayError, build_messages
from .world import Experiment, Record, Resource, World, perceive


class Provider(Protocol):
    def decide(self, context: dict, schema: dict) -> tuple[str, dict]: ...


class Proposal(Record):
    action: Literal[
        "design",
        "revise",
        "test",
        "assist",
        "produce",
        "teach",
        "offer_method",
        "buy_method",
        "idea",
        "abandon",
        "travel",
        "settle",
        "cultivate",
        "parent",
        "dispute",
        "contest",
        "yield_claim",
        "share_map",
        "invite",
        "agree",
        "refuse",
        "leave_pact",
        "move",
        "rest",
        "consume",
        "gather",
        "give",
        "say",
        "offer",
        "accept",
        "decline",
        "propose",
        "join",
        "exit",
        "deposit",
        "withdraw",
        "found",
        "enlist",
        "resign",
        "motion",
        "support",
        "oppose",
        "contribute",
        "disburse",
        "vend",
        "hire",
        "retract",
        "fulfill",
        "list_goods",
        "buy",
        "lend",
        "borrow",
        "repay",
        "post_job",
        "work",
        "cancel",
    ]
    pact: social.Pact | None = None
    organization: str | None = Field(default=None, pattern=r"^a[0-9]{3}$")
    kind: Literal["club", "enterprise", "council"] | None = None
    title: str | None = Field(default=None, min_length=1, max_length=40)
    rule: (
        Literal["majority", "unanimity", "levy", "repeal", "elect", "recall", "grant"]
        | None
    ) = None
    plan: str | None = Field(default=None, min_length=1, max_length=100)
    goal: str | None = Field(default=None, min_length=1, max_length=100)
    reflection: str | None = Field(default=None, min_length=1, max_length=140)
    repeat: bool = False
    attitude: Literal["warm", "neutral", "cold"] | None = None
    requested: Resource | None = None
    summary: str = Field(min_length=1, max_length=160)
    resource: Resource | None = None
    target: str | None = Field(default=None, min_length=1, max_length=24)
    message: str | None = Field(default=None, min_length=1, max_length=200)

    @model_validator(mode="after")
    def arguments(self) -> Self:
        expected = {
            **archipelago.ARGS,
            "invite": {"target", "pact", "title"},
            "agree": {"target"},
            "refuse": {"target"},
            "leave_pact": {"target", "pact"},
            "move": {"target"},
            "rest": set(),
            "vend": {"organization", "resource", "requested"},
            "hire": {"organization", "resource", "requested"},
            "retract": {"organization"},
            "fulfill": {"organization"},
            "post_job": {"resource", "requested"},
            "list_goods": {"resource", "requested"},
            "lend": {"resource", "requested"},
            "buy": {"target"},
            "work": {"target"},
            "borrow": {"target"},
            "repay": {"target"},
            "cancel": set(),
            "found": {"title", "kind", "rule"},
            "enlist": {"organization"},
            "resign": {"organization"},
            "motion": {"organization", "rule"},
            "support": {"organization"},
            "oppose": {"organization"},
            "contribute": {"organization", "resource"},
            "disburse": {"organization", "target", "resource"},
            "propose": set(),
            "join": set(),
            "exit": set(),
            "deposit": {"resource"},
            "withdraw": {"resource"},
            "gather": {"resource"},
            "consume": {"resource"},
            "offer": {"target", "resource", "requested"},
            "accept": {"target"},
            "decline": {"target"},
            "give": {"resource", "target"},
            "say": {"target", "message"},
        }
        if self.action == "found" and self.rule not in {"majority", "unanimity"}:
            raise ValueError("Founding requires a voting procedure")
        if self.action == "motion":
            if self.rule is None:
                raise ValueError("Unknown motion")
            if self.rule in {"levy", "grant"}:
                expected["motion"].add("resource")
            if self.rule in {"elect", "grant"}:
                expected["motion"].add("target")
        if (
            self.model_dump(exclude_none=True).keys()
            - {"action", "summary", "goal", "plan", "reflection", "repeat", "attitude"}
            != expected[self.action]
        ):
            raise ValueError("Incorrect action arguments")
        if self.attitude and self.action not in SOCIAL:
            raise ValueError("Appraisal requires interaction")
        if self.repeat and self.action != "gather":
            raise ValueError("Only gathering can repeat")
        for text in (
            self.title,
            self.message,
            self.summary,
            self.target,
            self.goal,
            self.plan,
            self.reflection,
        ):
            if text and not text.isprintable():
                raise ValueError("Control character")
        return self


ENTERPRISE = {"vend", "hire", "retract", "fulfill"}
MARKET = {*market.POSTINGS, *market.TAKE.values(), "repay", "cancel"}
GOVERNANCE = {
    "found",
    "enlist",
    "resign",
    "motion",
    "support",
    "oppose",
    "contribute",
    "disburse",
}
COMMONS = {"propose", "join", "exit", "deposit", "withdraw"}
SOCIAL = {"give", "say", "offer", "accept", "decline"}
SCHEMA = Proposal.model_json_schema()


def apply(world: World, actor: str, p: Proposal, *, audit: dict | None = None) -> str:
    agent = world.agents[actor]
    if world.atlas.get("protocol") == 2 and (
        actor in world.atlas["deaths"]
        or actor in world.atlas["passages"]
        or agent.age < 18
    ):
        return "inactive"
    site = world.sites[agent.location]
    item = p.resource
    if p.action in archipelago.ARGS:
        if not world.atlas:
            return "disabled"
        return archipelago.act(world, actor, p, audit if audit is not None else {})
    if p.action == "move":
        if p.target not in site.routes:
            return "unreachable"
        agent.location = p.target
        if world.atlas:
            archipelago.sight(world, actor, audit if audit is not None else {})
    elif p.action == "gather":
        assert item is not None
        if not site.stock.get(item, 0):
            return "unavailable"
        site.stock[item] -= 1
        agent.inventory[item] += 1
        if world.institutions:
            recipient = governance.collect(world, actor, item)
            if recipient and audit is not None:
                audit["levy"] = {
                    "organization": recipient,
                    "resource": item,
                    "units": 1,
                }
    elif p.action == "consume":
        assert item is not None
        if item not in agent.needs or not agent.inventory[item]:
            return "cannot_consume"
        agent.inventory[item] -= 1
        agent.needs[item] = max(0, agent.needs[item] - 50)
    elif p.action in ENTERPRISE:
        return enterprise.apply(world, actor, p)
    elif p.action in MARKET:
        return market.apply(world, actor, p)
    elif p.action in GOVERNANCE:
        return governance.apply(world, actor, p) if world.institutions else "disabled"
    elif p.action in COMMONS:
        return commons.apply(world, actor, p) if world.storehouses else "disabled"
    elif p.action in social.PACT_ACTIONS:
        return social.pact_action(world, actor, p)
    elif p.action in SOCIAL:
        return social.interact(world, actor, p)
    return "accepted"


def available(context: dict) -> dict:
    """Constrain the decoder to actions known to the actor. Revalidate on execution."""
    inventory = context["self"]["inventory"]
    held = [k for k, v in sorted(inventory.items()) if v]
    peers = list(context["peers"])
    offers = list(context["social"]["offers"])
    choices = {
        "move": {"target": context["site"]["routes"]},
        "consume": {"resource": [r for r in held if r != "wood"]},
        "gather": {
            "resource": [r for r, v in sorted(context["site"]["stock"].items()) if v]
        },
        "say": {"target": peers, "message": None},
        "give": {"target": peers, "resource": held},
        "offer": {
            "target": peers,
            "resource": held,
            "requested": ["food", "water", "wood"],
        },
        "accept": {"target": offers},
        "decline": {"target": offers},
        "rest": {},
    }
    if local := context.get("storehouse"):
        for operation in local["actions"]:
            if operation == "deposit":
                choices[operation] = {"resource": held}
            elif operation == "withdraw":
                choices[operation] = {
                    "resource": [r for r, v in sorted(local["stock"].items()) if v]
                }
            else:
                choices[operation] = {}
    variants = []
    alternatives = list(choices.items())
    if pacts := context.get("pacts"):
        alternatives.append(
            (
                "invite",
                {
                    "target": peers,
                    "pact": [
                        p
                        for p in get_args(social.Pact)
                        if "local" in context or p not in social.REGIONAL_PACTS
                    ],
                    "title": None,
                },
            )
        )
        for operation in ("agree", "refuse"):
            alternatives.append((operation, {"target": list(pacts["invitations"])}))
        for other, agreements in pacts["active"].items():
            alternatives.append(
                ("leave_pact", {"target": [other], "pact": list(agreements)})
            )
    if "organizations" in context:
        alternatives.extend(governance.choices(context))
        alternatives.extend(market.choices(context))
        alternatives.extend(enterprise.choices(context))
    if "local" in context:
        alternatives.extend(archipelago.choices(context))
    for action, fields in alternatives:
        if any(v == [] for v in fields.values()):
            continue
        props = {
            "action": {"enum": [action]},
            "summary": {"type": "string", "minLength": 1, "maxLength": 160},
        }
        for key, values in fields.items():
            props[key] = (
                {"enum": values}
                if values
                else {
                    "type": "string",
                    "minLength": 1,
                    "maxLength": 24
                    if key == "target"
                    else 40
                    if key == "title"
                    else 200,
                }
            )
        required = list(props)
        if action in SOCIAL:
            props["attitude"] = {"enum": ["warm", "neutral", "cold"]}
        if action == "gather":
            props["repeat"] = {"type": "boolean"}
        for key in ["plan", "reflection", "goal"] if context["reflect"] else ["plan"]:
            props[key] = {"type": "string", "minLength": 1, "maxLength": 100}
        if context["reflect"]:
            required.append("reflection")
        variants.append(
            {
                "type": "object",
                "properties": props,
                "required": required,
                "additionalProperties": False,
            }
        )
    return {"anyOf": variants}


def token_reserve(config: Experiment) -> int:
    # Structured adapters include a full schema outside the model observation.
    if any(
        n.startswith("provider:") for n in (config.model, *config.assignments.values())
    ):
        from .providers import MAX_INPUT, MAX_OUTPUT

        return MAX_INPUT + MAX_OUTPUT
    return config.context_limit


def exhausted(world: World, config: Experiment) -> bool:
    size = (
        world.atlas["next_round_size"]
        if "next_round_size" in world.atlas
        else sum(
            a.age >= 18 and k not in world.atlas["deaths"]
            for k, a in world.agents.items()
        )
        if world.atlas
        else config.population
    )
    return (
        world.budget_blocked
        or world.tick >= config.duration_hours
        or world.decisions + (size if config.study else 1) > config.max_decisions
        or config.max_tokens is not None
        and world.tokens + token_reserve(config) * (size if config.study else 1)
        > config.max_tokens
    )


def prepare_turn(world: World, config: Experiment, actor: str) -> dict:
    agent = world.agents[actor]
    site = world.sites[agent.location]
    agent.memory.observe(world.tick, agent.location, site.stock, site.routes)
    context = perceive(world, actor, config.recall_limit)
    if config.study and not world.atlas:
        context["survival"] = (
            "Find water at the spring, food in the fields and wood in the forest. Travel only by listed routes."
        )
        context["self"]["preferences"] = Random(
            f"preferences:{config.seed}:{actor}"
        ).sample(
            [
                "working together",
                "quiet work",
                "exploring",
                "planning ahead",
                "sharing meals",
            ],
            2,
        )
    agent.turns += 1
    context["reflect"] = agent.turns % config.reflection_interval == 0
    context["priority"] = {
        "goal": agent.goal,
        "needs": dict(agent.needs),
        "plan": agent.plan,
    }
    # Reconsider a repeated choice without imposing a different outcome.
    recent = [e.get("proposal") or {} for e in agent.memories if "outcome" in e][-2:]
    if (
        len(recent) == 2
        and recent[0].get("action")
        and recent[0]["action"] == recent[1].get("action")
    ):
        context["reconsider"] = recent[0]["action"]
    return context


def take_turn(
    world: World,
    config: Experiment,
    actor: str,
    provider: Provider,
    prepared: dict | None = None,
    result: tuple[str, dict] | GatewayError | None = None,
) -> dict:
    agent = world.agents[actor]
    context = prepared if prepared is not None else prepare_turn(world, config, actor)
    event = {
        "tick": world.tick,
        "actor": actor,
        "location": agent.location,
        "proposal": None,
        "source": "model",
        "trigger": "interaction"
        if agent.notified and not config.study
        else "scheduled",
    }
    if world.atlas:
        event["observation"] = context
        event["prompt_version"] = config.study.split("/")[0]
        event["origin"] = world.atlas["origins"][actor]
        event["model"] = config.model_for(actor)
    routine = agent.routine
    agent.routine = None
    agent.notified = False
    try:
        if (
            routine
            and (prepared is None or (world.atlas and result is None))
            and event["trigger"] == "scheduled"
            and not context["reflect"]
            and max(agent.needs.values()) < 80
        ):
            event.update(
                source="routine", usage={"input_tokens": 0, "output_tokens": 0}
            )
            proposal = Proposal(
                action="gather",
                resource=routine,
                summary="Repeat previous gathering plan",
            )
        else:
            if isinstance(result, GatewayError):
                raise result
            raw, event["usage"] = (
                result
                if result is not None
                else provider.decide(context, available(context))
            )
            if config.record_responses:
                event["response_json"] = json.dumps(raw)
            proposal = Proposal.model_validate_json(raw)
        event["proposal"] = proposal.model_dump(
            exclude_none=True, exclude_defaults=True
        )
        peer = proposal.target if proposal.action in SOCIAL else None
        if proposal.action in archipelago.ARGS and not any(
            all(
                key in variant["properties"]
                and (
                    "enum" not in variant["properties"][key]
                    or getattr(proposal, key) in variant["properties"][key]["enum"]
                )
                for key in ["action", *archipelago.ARGS[proposal.action]]
            )
            for variant in available(context)["anyOf"]
        ):
            event["outcome"] = "unavailable"
        elif (
            proposal.action in MARKET
            and proposal.target
            and proposal.target
            not in {c["issuer"] for c in context.get("contracts", [])}
        ):
            event["outcome"] = "no_local_order"
        elif proposal.organization and proposal.organization not in {
            o["id"] for o in context.get("organizations", [])
        }:
            event["outcome"] = "unknown_organization"
        elif proposal.action == "invite" and proposal.target not in context["peers"]:
            event["outcome"] = "invalid_recipient"
        elif proposal.action in {
            "agree",
            "refuse",
        } and proposal.target not in context.get("pacts", {}).get("invitations", {}):
            event["outcome"] = "no_invitation"
        elif peer and peer not in context["peers"]:
            event["outcome"] = "invalid_recipient"
        elif (
            proposal.action in {"accept", "decline"}
            and peer not in context["social"]["offers"]
        ):
            event["outcome"] = "no_active_offer"
        else:
            before = social.relationship(world, actor, peer) if peer else None
            terms = (
                agent.offers.get(peer)
                if proposal.action in {"accept", "decline"}
                else None
            )
            if proposal.action in COMMONS and world.storehouses:
                previous = world.commons.get(agent.location)
                event["institution_before"] = (
                    previous.model_dump() if previous else None
                )
            if proposal.action in GOVERNANCE | ENTERPRISE and world.institutions:
                org_id = proposal.organization or actor
                prior = world.organizations.get(org_id)
                event["organization_before"] = prior.model_dump() if prior else None
            if proposal.action in ENTERPRISE and world.institutions:
                existing = world.orders.get(org_id)
                event["order_before"] = existing.model_dump() if existing else None
            if proposal.action in MARKET and world.institutions:
                issuer = proposal.target or actor
                contract = world.contracts.get(issuer)
                event["contract_before"] = contract.model_dump() if contract else None
            if proposal.action in {"agree", "refuse"}:
                event["invitation"] = context["pacts"]["invitations"][proposal.target]
            event["outcome"] = apply(world, actor, proposal, audit=event)
            if "contract_before" in event:
                updated_contract = world.contracts.get(issuer)
                event["contract_after"] = (
                    updated_contract.model_dump() if updated_contract else None
                )
            if "order_before" in event:
                placed = world.orders.get(org_id)
                event["order_after"] = placed.model_dump() if placed else None
            if "organization_before" in event:
                active = world.organizations.get(org_id)
                event["organization_after"] = active.model_dump() if active else None
            if "institution_before" in event:
                current = world.commons.get(agent.location)
                event["institution_after"] = current.model_dump() if current else None
            if event["outcome"] == "accepted":
                if terms:
                    event["exchange"] = terms.model_dump()
                if peer:
                    after = social.relationship(world, actor, peer)
                    event["bonds"] = {
                        actor: agent.bonds[peer].model_dump(),
                        peer: world.agents[peer].bonds[actor].model_dump(),
                    }
                    if before != after:
                        event["relationship"] = {"before": before, "after": after}
                if proposal.repeat:
                    agent.routine = proposal.resource
                if proposal.plan:
                    agent.plan = proposal.plan
                if context["reflect"]:
                    if proposal.goal:
                        agent.goal = proposal.goal
                    if proposal.reflection:
                        agent.reflections = (agent.reflections + [proposal.reflection])[
                            -6:
                        ]
    except ValidationError:
        event["outcome"] = "invalid_proposal"
    except GatewayError as exc:
        event.update(
            outcome="provider_error",
            error=str(exc),
            usage={"attempts": exc.attempts, "latency_ms": exc.latency_ms},
        )
        if exc.cost_micros is not None:
            event["usage"].update(
                cost_micros=exc.cost_micros,
                model=config.assignments.get(actor, config.model),
            )
        if exc.budget_blocked:
            event["usage"]["budget_blocked"] = True
            world.budget_blocked = True
    usage = event["usage"]
    world.cost_micros += usage.get("cost_micros", 0)
    counts = [usage.get(k) for k in ("input_tokens", "output_tokens")]
    charged = sum(counts) if None not in counts else config.context_limit
    if "cost_micros" in usage and None in counts:
        charged = token_reserve(config) if usage.get("attempts") else 0
    event["budget_tokens"] = charged
    world.tokens += charged
    agent.frustration = max(
        0, min(100, agent.frustration + (-5 if event["outcome"] == "accepted" else 15))
    )
    memory = {k: event[k] for k in ("tick", "location", "proposal", "outcome")}
    if "exchange" in event:
        memory["proposal"] = {**event["proposal"], **event["exchange"]}
    if event.get("contract_before") and event["outcome"] == "accepted":
        memory["proposal"] = {
            **event["proposal"],
            **{key: event["contract_before"][key] for key in ("resource", "requested")},
        }
    if "levy" in event:
        memory["levy"] = event["levy"]
    if world.atlas and event["outcome"] == "accepted":
        for contact in world.atlas["contacts"].values():
            if (
                contact["witness"] == actor
                and contact["initiator"] in context["peers"]
                and "response" not in contact
                and proposal.target == contact["initiator"]
            ):
                contact["response"] = {"hour": world.tick, "action": proposal.action}
                event["contact_response"] = contact["initiator"]
        if proposal.action == "agree" and event["invitation"]["pact"] == "truce":
            pair = sorted([actor, proposal.target])
            if pair in world.atlas["disputes"]:
                world.atlas["disputes"].remove(pair)
    if world.atlas.get("protocol") == 2 and event["source"] == "model":
        # Persist the exact user payload, including the legal action fields.
        event["observation"] = json.loads(
            build_messages(context, available(context))[1]["content"]
        )
    agent.remember(memory)
    return event


def advance(
    current: World, config: Experiment, provider: Provider
) -> tuple[World, list[dict]]:
    if exhausted(current, config):
        raise ValueError("Run limit reached")
    world = current.model_copy(deep=True)
    world.tick += 1
    events = []
    if world.institutions:
        events.extend(governance.expire(world))
        events.extend(market.expire(world))
        events.extend(enterprise.expire(world))
    for route in config.connections:
        if route.tick == world.tick:
            world.sites[route.left].routes.append(route.right)
            world.sites[route.right].routes.append(route.left)
            events.append(
                {
                    "tick": world.tick,
                    "actor": "researcher",
                    "source": "researcher",
                    "trigger": "scheduled",
                    "location": route.left,
                    "outcome": "applied",
                    "proposal": {
                        "action": "open_route",
                        "target": route.right,
                        "summary": f"Opened passage between {route.left} and {route.right}",
                    },
                }
            )
    for change in config.interventions:
        if change.tick == world.tick:
            stock = world.sites[change.location].stock
            prior = stock.get(change.resource, 0)
            stock[change.resource] = change.quantity
            events.append(
                {
                    "actor": "researcher",
                    "source": "researcher",
                    "trigger": "scheduled",
                    "tick": world.tick,
                    "location": change.location,
                    "outcome": "applied",
                    "before": prior,
                    "after": change.quantity,
                    "proposal": {
                        "action": "set_stock",
                        "resource": change.resource,
                        "summary": f"Set local stock from {prior} to {change.quantity}",
                    },
                }
            )
    if world.atlas:
        events.extend(archipelago.clock(world))
    scheduled = (world.tick - 1) % config.decision_interval == 0
    order = []
    for key, agent in sorted(world.agents.items()):
        if world.atlas and (
            key in world.atlas["deaths"]
            or key in world.atlas["passages"]
            or agent.age < 18
        ):
            continue
        for item, rate in (("food", 4), ("water", 6)):
            agent.needs[item] = min(100, agent.needs[item] + rate)
        if scheduled or (
            not config.study and config.react_to_messages and agent.notified
        ):
            order.append(key)
    Random(f"{config.seed}:{world.tick}").shuffle(order)
    if config.study and order:
        # Freeze all private observations before allowing any action to settle.
        contexts = [prepare_turn(world, config, actor) for actor in order]
        if world.atlas:
            from copy import deepcopy

            contexts = deepcopy(contexts)

        # A confirmed one-turn routine consumes the same opportunity as inference.
        def routine_due(ctx):
            return (
                world.atlas
                and world.agents[ctx["id"]].routine
                and not ctx["reflect"]
                and max(ctx["self"]["needs"].values()) < 80
            )

        calls = [ctx for ctx in contexts if not routine_due(ctx)]
        requests = [(context, available(context)) for context in calls]
        batch = getattr(provider, "decide_many", None)
        if batch and requests:
            answers = batch(requests)
        else:
            answers = []
            for context, schema in requests:
                try:
                    answers.append(provider.decide(context, schema))
                except GatewayError as exc:
                    answers.append(exc)
        results = {
            ctx["id"]: answer for ctx, answer in zip(calls, answers, strict=True)
        }
        for actor, context in zip(order, contexts, strict=True):
            answer = results.get(actor)
            world.decisions += 1
            events.append(take_turn(world, config, actor, provider, context, answer))
        archipelago.reserve_round(world, config)
        return world, events
    for actor in order:
        if (
            world.budget_blocked
            or world.decisions >= config.max_decisions
            or (
                config.max_tokens is not None
                and world.tokens + token_reserve(config) > config.max_tokens
            )
        ):
            break
        world.decisions += 1
        events.append(take_turn(world, config, actor, provider))
    archipelago.reserve_round(world, config)
    return world, events


def provider_failed(events: list[dict]) -> bool:
    calls = [e for e in events if e.get("source") == "model"]
    return bool(calls) and all(e["outcome"] == "provider_error" for e in calls)
