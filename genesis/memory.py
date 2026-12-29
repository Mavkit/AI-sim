"""Bounded, private memory built from one agent's observations and outcomes."""

import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

MAX_EPISODES = 32
MAX_OBSERVATIONS = 16
MAX_RECALL = 6


class Observation(BaseModel):
    tick: int
    location: str
    stock: dict[str, int]
    routes: list[str]


class Episode(BaseModel):
    tick: int
    source: Literal["self", "reported", "received"]
    action: str
    location: str | None = None
    outcome: str
    target: str | None = None
    sender: str | None = None
    resource: str | None = None
    requested: str | None = None
    organization: str | None = None
    rule: str | None = None
    message: str | None = None
    urgency: int = Field(ge=0, le=100)
    count: int = 1

    def signature(self) -> tuple:
        return (
            self.source,
            self.location,
            self.action,
            self.outcome,
            self.target,
            self.sender,
            self.resource,
            self.requested,
            self.organization,
            self.rule,
            self.message,
        )

    def salience(self) -> float:
        importance = (
            2
            if self.action in ("give", "say", "offer", "accept", "decline")
            else int(self.outcome != "accepted")
        )
        return importance + self.urgency / 100


def _terms(text: str) -> set[str]:
    return set(re.findall(r"\w+", text.casefold())) - {
        "a",
        "an",
        "the",
        "to",
        "and",
        "for",
        "my",
    }


class Memory(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    observations: list[Observation] = Field(
        default_factory=list, max_length=MAX_OBSERVATIONS
    )
    episodes: list[Episode] = Field(default_factory=list, max_length=MAX_EPISODES)

    def observe(self, tick: int, location: str, stock: dict, routes: list[str]) -> None:
        """Only a direct visit can refresh the last known resources and routes."""
        seen = Observation(tick=tick, location=location, stock=stock, routes=routes)
        self.observations = [o for o in self.observations if o.location != location]
        self.observations = [*self.observations, seen][-MAX_OBSERVATIONS:]

    def record(self, event: dict, urgency: int) -> None:
        """Project only public action fields, with no model notes or private plans."""
        sender = event.get("from")
        proposal = event if sender else event.get("proposal") or {}
        tick = event.get("tick", event.get("hour"))
        if tick is None or not proposal.get("action"):
            return
        action = proposal["action"]
        source = "self"
        if sender:
            source = "reported" if action == "say" else "received"
        episode = Episode(
            tick=tick,
            location=event.get("location"),
            source=source,
            sender=sender,
            target=proposal.get("target"),
            action=action,
            outcome=event.get("outcome", "accepted"),
            resource=proposal.get("resource"),
            requested=proposal.get("requested"),
            organization=proposal.get("organization"),
            rule=proposal.get("rule"),
            message=proposal.get("message"),
            urgency=urgency,
        )
        # Collapse identical experiences while retaining their latest time and peak urgency.
        signature = episode.signature()
        for index, previous in enumerate(self.episodes):
            if previous.signature() == signature:
                episode.count += previous.count
                episode.urgency = max(previous.urgency, urgency)
                self.episodes.pop(index)
                break
        self.episodes = [*self.episodes, episode][-MAX_EPISODES:]

    def recall(
        self, tick: int, goal: str, location: str, peers: list[str], limit: int
    ) -> dict:
        """Rank locally, breaking ties deterministically by time then insertion order."""
        query = _terms(goal)
        visible = set(peers)

        def rank(item: Observation | Episode) -> tuple[float, int]:
            terms = _terms(item.location or "")
            score = 2 / (1 + (tick - item.tick) / 24)
            if isinstance(item, Episode):
                score += item.salience() + int(item.location == location)
                if item.sender in visible or item.target in visible:
                    score += 2
                for value in item.signature():
                    if value:
                        terms.update(_terms(value))
            else:
                terms.update(k for k, v in item.stock.items() if v)
                terms.update(item.routes)
            return (score + 4 * len(terms & query) / max(1, len(query)), item.tick)

        result: dict[str, list[dict]] = {"observations": [], "episodes": []}
        # The current site is always supplied separately by live perception.
        candidates: list[Observation | Episode] = [
            o for o in self.observations if o.location != location and o.tick <= tick
        ]
        candidates.extend(e for e in self.episodes if e.tick <= tick)
        for item in sorted(candidates, key=rank, reverse=True)[
            : max(0, min(limit, MAX_RECALL))
        ]:
            if isinstance(item, Episode):
                result["episodes"].append(
                    item.model_dump(exclude_none=True, exclude={"urgency"})
                )
            else:
                result["observations"].append(item.model_dump())
        return result
