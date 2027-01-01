"""Headless runner. Stdout is JSON data and stderr is structured progress."""

import argparse
import json
import os
import sys
from copy import copy
from pathlib import Path
from time import time

import psycopg
from pydantic import ValidationError

from . import choice_review, ecology, generations
from .coordination import exclusive_inference
from .engine import (
    AidProposal,
    AidReply,
    CivicProposal,
    EcologyProposal,
    LearningProposal,
    LegacyProposal,
    LegacyReply,
    ReplyProposal,
    ResourceProposal,
    ScarcityProposal,
    advance,
    exhausted,
    provider_failed,
)
from .gateway import OPTIONS, PROMPT_VERSION, GatewayError, Ollama, study_prompt
from .scheduler import Scheduler
from .store import Store
from .world import Experiment, World, island

VERSION = {"prompt": PROMPT_VERSION, "options": OPTIONS, "engine": 2}


class LocalModels:
    def __init__(
        self,
        config: Experiment,
        run_id: str | None = None,
        *,
        allow_external: bool = False,
    ):
        from .providers import configured

        self.ledger: tuple[Store, str] | None = None
        if config.study and any(
            name.startswith("provider:")
            for name in (config.model, *config.assignments.values())
        ):
            raise ValueError("Study models must use native Ollama")
        self.config = config
        self.scheduler = Scheduler(config, run_id) if config.study else None
        self.models = {
            name: configured(name.removeprefix("provider:"), config.timeout_seconds)
            if name.startswith("provider:")
            else Ollama(
                name,
                config.timeout_seconds,
                "http://127.0.0.1:11434"
                if config.study
                else os.getenv("OLLAMA_ENDPOINT", "http://127.0.0.1:11434"),
            )
            for name in {config.model, *config.assignments.values()}
        }

        for model in self.models.values():
            if getattr(model, "external", False) and not allow_external:
                raise ValueError(
                    "External providers require explicit --allow-external on each run or resume"
                )
            reserve = getattr(model, "reserve_micros", 0)
            if reserve > (config.max_cost_micros or 0):
                raise ValueError("Missing or insufficient max_cost_micros")

        if config.study:
            for model in self.models.values():
                if config.study == ecology.LEGACY:
                    model.recover_context = True
                model.keep_alive = config.keep_alive_seconds
                model.options["num_ctx"] = self.scheduler.context_window
                # 006E may include reflection, work and multiple remarks together.
                # Keep historical versions and cached answers intact on resume.
                if config.study in generations.DIALOGUE_STUDIES:
                    model.options["num_predict"] = 512
                model.system_prompt = study_prompt(config.language, config.study)
                if config.reasoning != "off":
                    model.think = config.reasoning

    def decide_many(self, requests):
        if not self.scheduler:
            raise RuntimeError("Batch decisions require a study.")
        return self.scheduler.batch(requests, self._request)

    def committed(self, tick: int = 0, finished: bool = False):
        if self.scheduler:
            self.scheduler.committed()
            if self.config.observer_model and tick and (tick % 24 == 0 or finished):
                self.scheduler.release()

    def decide(self, context, schema):
        if self.scheduler:
            result = self.decide_many([(context, schema)])[0]
            if isinstance(result, GatewayError):
                raise result
            return result
        name = self.config.model_for(context["id"])
        if name.startswith("provider:"):
            return self._request(context, schema)
        with exclusive_inference():
            return self._request(context, schema)

    def _request(
        self, context: dict, schema: dict, *, recovery=None
    ) -> tuple[str, dict]:
        name = self.config.model_for(context["id"])
        model = self.models[name]
        if recovery:
            model = copy(model)
            model.options = {**model.options, **recovery}
        reserve = getattr(model, "reserve_micros", 0)
        if reserve:
            if not self.ledger:
                raise RuntimeError("No durable provider budget")
            db, run = self.ledger
            if not db.reserve(run, context["hour"], reserve):
                error = GatewayError(f"{name}: spending limit or stale checkpoint")
                error.budget_blocked = True
                error.cost_micros = 0
                raise error
        try:
            if self.config.study in ecology.EXPLICIT_STUDIES and "reply_to" in context:
                response, usage = choice_review.review(
                    model.decide,
                    context,
                    schema,
                    LegacyReply
                    if self.config.study == ecology.LEGACY
                    else AidReply
                    if self.config.study in ecology.AID_STUDIES
                    else ReplyProposal,
                )
            elif self.config.study in ecology.GUIDED and "resource_choices" in context:
                response, usage = choice_review.review(
                    model.decide,
                    context,
                    schema,
                    LegacyProposal
                    if self.config.study == ecology.LEGACY
                    else CivicProposal
                    if self.config.study in ecology.CIVIC_STUDIES
                    else AidProposal
                    if self.config.study in ecology.AID_STUDIES
                    else ResourceProposal
                    if self.config.study in ecology.EXPLICIT_STUDIES
                    else ScarcityProposal
                    if self.config.study in ecology.SCARCITY_STUDIES
                    else LearningProposal
                    if self.config.study in ecology.LEARNERS
                    else EcologyProposal,
                )
            else:
                response, usage = model.decide(context, schema)
        except GatewayError as exc:
            if reserve and exc.cost_micros is not None:
                db.release_unused(run, reserve - exc.cost_micros)
            exc.args = (f"{name}: {exc}",)
            raise
        if reserve:
            db.release_unused(run, reserve - usage["cost_micros"])
        if self.config.study in generations.DIALOGUE_STUDIES:
            usage = {
                **usage,
                "num_predict": model.options["num_predict"],
                "num_ctx": model.options["num_ctx"],
            }
        return response, {**usage, "model": name}


def log(**fields):
    print(json.dumps(fields), file=sys.stderr, flush=True)


def main() -> int:
    parser = argparse.ArgumentParser(prog="genesis")
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("run", "resume", "export", "fork", "replay", "digest"):
        sub = commands.add_parser(name)
        if name == "run":
            sub.add_argument(
                "--config", type=Path, default=Path("experiments/island.json")
            )
            sub.add_argument("--model")
        else:
            sub.add_argument("run_id")
        if name == "digest":
            sub.add_argument("--days", type=int, choices=(1, 7), default=1)
        if name == "fork":
            sub.add_argument("--tick", type=int, required=True)
        if name in {"run", "resume"}:
            sub.add_argument(
                "--allow-external",
                action="store_true",
                help="Authorize configured external inference for this invocation",
            )
            sub.add_argument("--hours", type=int, default=1)
            sub.add_argument(
                "--approve-extended",
                action="store_true",
                help="Approve more than one day of shared-world simulation",
            )
    args = parser.parse_args()
    if getattr(args, "hours", 1) < 1:
        parser.error("--hours must be positive")
    with Store(os.environ["DATABASE_URL"]) as db:
        version = VERSION
        if args.command == "run":
            data = json.loads(args.config.read_text())
            if args.model and isinstance(data, dict):
                data["model"] = args.model
            config = Experiment.model_validate(data)
            if config.study:
                raise ValueError(
                    "Create benchmarked studies in the native manager, then use resume."
                )
            world = island(config)
            run = None
        else:
            run = args.run_id
            spec, state = db.load(run)
            if args.command == "digest":
                from .periods import generate

                for report in generate(db, run, args.days):
                    sys.stdout.write(report)
                return 0
            if args.command == "replay":
                from .replay import verify

                print(json.dumps(verify(db, run, VERSION)))
                return 0
            if args.command == "fork":
                if spec["version"] != VERSION:
                    raise ValueError("Fork requires the original runtime")
                print(
                    json.dumps({"run_id": db.fork(run, args.tick), "tick": args.tick})
                )
                return 0
            if args.command == "export":
                print(
                    json.dumps({"id": run, "config": spec, "state": state})[:-1]
                    + ',"events":['
                )
                for index, event in enumerate(db.events(run)):
                    if event["tick"] > state["tick"]:
                        break
                    print(("," if index else "") + json.dumps(event))
                print("]}")
                return 0
            if spec["version"] != version:
                raise ValueError("Incompatible runtime version")
            config = Experiment.model_validate(spec["experiment"])
            world = World.model_validate(state)
        if config.geography and args.hours > 24 and not args.approve_extended:
            raise ValueError("Extended shared-world runs require --approve-extended")
        model = LocalModels(config, run, allow_external=args.allow_external)
        if not run:
            run = db.create(
                {"experiment": config.model_dump(), "version": version},
                world.model_dump(),
            )
        model.ledger = (db, run)
        log(run_id=run, start=world.tick)
        status = "paused"
        for _ in range(args.hours):
            if config.deadline and time() >= config.deadline:
                status = "deadline"
                break
            if exhausted(world, config):
                break
            candidate, events = advance(world, config, model)
            if config.study and any(e["outcome"] == "provider_error" for e in events):
                status = "provider_error"
                break
            world = candidate
            db.commit(run, world.tick, world.model_dump(), events)
            finished = exhausted(world, config)
            model.committed(world.tick, finished)
            if (
                config.study
                and config.observer_model
                and (world.tick % 24 == 0 or finished)
            ):
                from manager.research import scheduled

                try:
                    scheduled(
                        run,
                        world.tick,
                        config.observer_model,
                        finished,
                        digest=config.model_digests[config.observer_model],
                        memory_limit_gib=config.memory_limit_gib,
                        dsn=os.environ["DATABASE_URL"],
                    )
                except RuntimeError as exc:
                    log(observer_error=str(exc), tick=world.tick)
            for event in events:
                log(**event)
            if provider_failed(events):
                status = "provider_error"
                break
        if status != "provider_error" and (exhausted(world, config)):
            status = "limit_reached"
        print(
            json.dumps(
                {
                    "run_id": run,
                    "tick": world.tick,
                    "decisions": world.decisions,
                    "status": status,
                }
            )
        )
        return 1 if status == "provider_error" else 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except ValidationError as exc:
        log(
            error=exc.errors(
                include_input=False, include_context=False, include_url=False
            )
        )
        sys.exit(2)
    except psycopg.Error as exc:
        log(error=type(exc).__name__, detail="Check database service and DATABASE_URL")
        sys.exit(2)
    except (KeyError, RuntimeError, ValueError, OSError) as exc:
        log(error=type(exc).__name__, detail=str(exc))
        sys.exit(2)
