"""Headless runner. Stdout is JSON data and stderr is structured progress."""

import argparse
import json
import os
import sys
from pathlib import Path

import psycopg
from pydantic import ValidationError

from .engine import advance, exhausted, provider_failed
from .gateway import OPTIONS, PROMPT_VERSION, GatewayError, Ollama
from .store import Store
from .world import Experiment, World, island

VERSION = {"prompt": PROMPT_VERSION, "options": OPTIONS, "engine": 2}


class LocalModels:
    def __init__(self, config: Experiment):
        self.config = config
        self.models = {
            name: Ollama(
                name,
                config.timeout_seconds,
                os.getenv("OLLAMA_ENDPOINT", "http://127.0.0.1:11434"),
            )
            for name in {config.model, *config.assignments.values()}
        }

    def decide(self, context: dict, schema: dict) -> tuple[str, dict]:
        name = self.config.assignments.get(context["id"], self.config.model)
        try:
            response, usage = self.models[name].decide(context, schema)
        except GatewayError as exc:
            raise GatewayError(f"{name}: {exc}", exc.attempts, exc.latency_ms) from exc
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
            sub.add_argument("--hours", type=int, default=1)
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
        model = LocalModels(config)
        if not run:
            run = db.create(
                {"experiment": config.model_dump(), "version": version},
                world.model_dump(),
            )
        log(run_id=run, start=world.tick)
        status = "paused"
        for _ in range(args.hours):
            if exhausted(world, config):
                break
            world, events = advance(world, config, model)
            db.commit(run, world.tick, world.model_dump(), events)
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
