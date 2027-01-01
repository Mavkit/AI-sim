"""Local experiment supervision. A checkpoint is the unit of pause and recovery."""

import asyncio
import os
from contextlib import contextmanager
from math import ceil
from pathlib import Path
from threading import Event, Lock
from time import time
from typing import Literal, get_args
from uuid import UUID

import psycopg
from fastapi import (
    APIRouter,
    BackgroundTasks,
    HTTPException,
    Query,
    WebSocket,
    WebSocketDisconnect,
)
from pydantic import Field
from starlette.concurrency import run_in_threadpool

from genesis.__main__ import VERSION, LocalModels
from genesis.engine import advance, exhausted, provider_failed
from genesis.gateway import OPTIONS, study_prompt
from genesis.store import Store
from genesis.world import Experiment, Record, Short, StockChange, World, island

from . import research, studies

DSN = "postgresql://genesis:genesis@127.0.0.1:55432/genesis"
READONLY = os.getenv("GENESIS_READ_ONLY") == "1"
router = APIRouter()
router.include_router(research.router)
gate = Lock()
pause = Event()
stop = Event()
active: str | None = None
errors: dict[str, str] = {}


Template = Literal[
    "island",
    "commons-study",
    "smallville",
    "mars",
    "corporation",
    "tribes",
    "challenge",
]
TEMPLATES = {
    name: Experiment.model_validate_json(
        (
            Path(__file__).resolve().parents[1] / "experiments" / f"{name}.json"
        ).read_text()
    )
    for name in get_args(Template)
}


class Trial(Record):
    template: Template = "island"
    decision_style: Literal["standard", "menu"] = "standard"
    institutions: bool = False
    storehouses: bool = False
    name: Short
    population: int = Field(ge=1, le=100)
    seed: int = Field(ge=-(2**53 - 1), le=2**53 - 1)
    duration_hours: int = Field(ge=1, le=8760)
    max_decisions: int = Field(ge=1, le=876000)
    decision_interval: int = Field(ge=1, le=24)


def recent():
    try:
        with Store(DSN, readonly=True) as db:
            return db.recent()
    except (psycopg.errors.UndefinedTable, psycopg.OperationalError):
        return []


@router.get("/api/runs")
def runs():
    return [{k: r[k] for k in ("id", "name", "tick")} for r in recent()]


@router.get("/api/runs/{uid}")
def inspect_run(uid: UUID, tick: int | None = None):
    try:
        with Store(DSN, readonly=True) as db:
            return db.inspection(str(uid), tick)
    except KeyError as exc:
        raise HTTPException(404, "Run unavailable") from exc


@router.get("/api/trials")
def trials():
    records = []
    for r in recent():
        if r["version"] != VERSION:
            continue
        size = r["population"] if r.get("study") else 1
        if r.get("next_round_size") is not None:
            size = r["next_round_size"]
        finished = (
            r.get("extinct") is True
            or r["tick"] >= r["duration_hours"]
            or r["decisions"] + size > r["max_decisions"]
            or (
                r["max_tokens"] is not None
                and r["tokens"] + size * (r.get("context_limit") or OPTIONS["num_ctx"])
                > r["max_tokens"]
            )
        )
        records.append(
            {
                **r,
                "running": r["id"] == active,
                "finished": finished,
                "error": errors.get(r["id"]),
            }
        )
    templates = [
        {
            "id": key,
            "fixed_population": key != "island",
            **spec.model_dump(
                include={
                    "name",
                    "seed",
                    "population",
                    "duration_hours",
                    "max_decisions",
                    "decision_interval",
                    "institutions",
                    "storehouses",
                }
            ),
        }
        for key, spec in TEMPLATES.items()
    ]
    return {
        "readonly": READONLY,
        "runs": records,
        "studies": studies.TEMPLATES,
        "templates": templates,
    }


def timed_arms(body, base):
    arms = studies.compile_study(body, base)
    result = []
    try:
        with Store(DSN, readonly=True) as db:
            for config, baseline in arms:
                samples = db.study_timings(config, VERSION)
                seconds = baseline
                if len(samples) >= max(5, config.population):
                    rounds = ceil(config.duration_hours / config.decision_interval)
                    seconds = ceil(
                        sum(samples)
                        * rounds
                        * config.population
                        / (1000 * len(samples))
                    )
                result.append(
                    (
                        config,
                        seconds,
                        len(samples)
                        if len(samples) >= max(5, config.population)
                        else 0,
                    )
                )
    except (psycopg.OperationalError, psycopg.errors.UndefinedTable):
        return [(config, baseline, 0) for config, baseline in arms]
    return result


@router.post("/api/trials/preview")
def preview(body: studies.Study):
    from .server import BASE

    try:
        return [
            {
                "name": config.name,
                "seconds": estimate,
                "timing_samples": samples,
                "assignments": config.assignments,
                "versions": config.model_digests,
            }
            for config, estimate, samples in timed_arms(body, BASE)
        ]
    except (ValueError, RuntimeError) as exc:
        raise HTTPException(422, str(exc)) from exc


@router.post("/api/trials")
def create(body: Trial | studies.Study):
    from .server import BASE, settings, start_db

    if not gate.acquire(False):
        raise HTTPException(409, "Another job is active")
    try:
        if isinstance(body, studies.Study):
            try:
                arms = timed_arms(body, BASE)
            except (ValueError, RuntimeError) as exc:
                raise HTTPException(422, str(exc)) from exc
            scores = settings().get("benchmarks", {})
            start_db()
            with Store(DSN) as db, db.transaction():
                ids = [
                    db.create(
                        {
                            "version": VERSION,
                            "experiment": config.model_dump(),
                            "estimated_seconds": seconds,
                            "timing_samples": samples,
                            **(
                                {
                                    "system_prompt": study_prompt(
                                        config.language, config.study
                                    )
                                }
                                if config.geography
                                else {}
                            ),
                            "benchmarks": {
                                k: scores[k]
                                for k in config.model_digests
                                if k in scores
                            },
                        },
                        island(config).model_dump(),
                    )
                    for config, seconds, samples in arms
                ]
            return {"id": ids[0], "ids": ids}
        base = TEMPLATES[body.template]
        if body.template != "island" and body.population != base.population:
            raise HTTPException(422, "This scenario has a fixed population")
        data = settings()
        data = data.get("scenario_models", {}).get(body.template, data)
        ids = {f"a{i + 1:03}" for i in range(body.population)}
        config = Experiment.model_validate(
            {
                **base.model_dump(),
                "enterprises": base.enterprises if body.institutions else [],
                **body.model_dump(exclude={"template"}),
                "model": data["default_model"],
                "assignments": {
                    k: v for k, v in data["assignments"].items() if k in ids
                },
                "profiles": {k: v for k, v in base.profiles.items() if k in ids},
            }
        )
        start_db()
        with Store(DSN) as db:
            run = db.create(
                {"version": VERSION, "experiment": config.model_dump()},
                island(config).model_dump(),
            )
        return {"id": run}
    except ValueError as exc:
        raise HTTPException(
            422,
            "Check the model and allow enough hours for all scheduled scenario events",
        ) from exc
    except (RuntimeError, psycopg.Error) as exc:
        raise HTTPException(503, "Check Docker Desktop and PostgreSQL") from exc
    finally:
        gate.release()


# The manager serializes trials. Keep only the current, uncommitted round
# in memory and never copy model responses or private prompts to viewers.
_turn_lock = Lock()
_turns: dict[str, list[dict]] = {}


@contextmanager
def spectator(run: str):
    def publish(event: dict):
        if event["outcome"] != "accepted":
            return
        turn = {key: event[key] for key in ("tick", "actor", "location", "outcome")}
        turn["proposal"] = {
            key: event["proposal"].get(key)
            for key in ("action", "target", "resource", "requested", "message")
        }
        with _turn_lock:
            turns = _turns.setdefault(run, [])
            if turns and turns[-1]["tick"] != event["tick"]:
                turns.clear()
            turns.append(turn)

    try:
        yield publish
    finally:
        with _turn_lock:
            _turns.pop(run, None)


@router.get("/api/runs/{uid}/turns")
def pending_turns(uid: UUID):
    with _turn_lock:
        return list(_turns.get(str(uid), []))


def execute(
    run: str,
    config: Experiment,
    world: World,
    step: bool,
    hours: int = 0,
    delay_ms: int = 0,
):
    until = world.tick + hours
    global active
    try:
        models = (
            LocalModels(config, run_id=run) if config.study else LocalModels(config)
        )
        if config.geography:
            models.scheduler.cancelled = stop.is_set
        with Store(DSN) as db, spectator(run) as publish:
            while not pause.is_set() and not exhausted(world, config):
                if config.deadline and time() >= config.deadline:
                    errors[run] = (
                        "Real-world deadline reached. Last completed hour preserved."
                    )
                    break
                world, events = advance(
                    world, config, models, None if config.study else publish
                )
                if stop.is_set():
                    break
                if config.study and any(
                    event["outcome"] == "provider_error" for event in events
                ):
                    failed = [e for e in events if e["outcome"] == "provider_error"]
                    first = failed[0]
                    errors[run] = (
                        f"Incomplete round at hour {world.tick}. {len(failed)} failed decisions. "
                        f"{first['actor']} — {first['error']}. Saved responses retained for resume."
                    )
                    break
                db.commit(run, world.tick, world.model_dump(), events)
                if config.study:
                    models.committed(world.tick, exhausted(world, config))
                    if config.observer_model:
                        try:
                            research.scheduled(
                                run,
                                world.tick,
                                config.observer_model,
                                exhausted(world, config),
                                digest=config.model_digests[config.observer_model],
                                memory_limit_gib=config.memory_limit_gib,
                            )
                        except RuntimeError as exc:
                            errors[run] = str(exc)
                if provider_failed(events):
                    errors[run] = (
                        "Inference unavailable. Check Ollama and the assigned models."
                    )
                    break
                if step or (hours and world.tick >= until):
                    break
                if delay_ms:
                    pause.wait(delay_ms / 1000)
    except RuntimeError as exc:
        errors[run] = f"Stopped at last committed checkpoint. {exc}"
    except (ValueError, OSError, psycopg.Error) as exc:
        errors[run] = f"Stopped at last committed checkpoint ({type(exc).__name__})."
    finally:
        active = None
        gate.release()


@router.post("/api/trials/{uid}/{action}")
def control(
    uid: UUID,
    action: Literal["start", "step", "pause", "stop"],
    tasks: BackgroundTasks,
    approved: bool = False,
    hours: int = Query(0, ge=0, le=8760),
    delay_ms: int = Query(0, ge=0, le=10000),
):
    global active
    from .server import guard_models

    run = str(uid)
    if action in ("pause", "stop"):
        if active != run:
            raise HTTPException(409, "Trial is not running")
        if action == "stop":
            stop.set()
        pause.set()
        return {"ok": True}
    if not gate.acquire(False):
        raise HTTPException(409, "Another job is active")
    queued = False
    try:
        with Store(DSN, readonly=True) as db:
            spec, state = db.load(run)
        if spec.get("version") != VERSION:
            raise HTTPException(409, "Incompatible runtime")
        config = Experiment.model_validate(spec["experiment"])
        world = World.model_validate(state)
        if exhausted(world, config):
            raise HTTPException(409, "Trial finished")
        if config.deadline and time() >= config.deadline:
            raise HTTPException(409, "Real-world deadline reached")
        if (
            config.geography
            and action == "start"
            and not approved
            and (hours or config.duration_hours - world.tick) > 24
        ):
            raise HTTPException(409, "Extended run requires explicit approval")
        if config.study:
            digests, _ = studies.qualify(set(config.model_digests))
            if digests != config.model_digests:
                raise HTTPException(
                    409,
                    "Model version changed. Restore the pinned model before resuming.",
                )
        guard_models(config)
        errors.pop(run, None)
        stop.clear()
        pause.clear()
        active = run
        if config.geography:
            tasks.add_task(
                execute, run, config, world, action == "step", hours, delay_ms
            )
        else:
            tasks.add_task(execute, run, config, world, action == "step")
        queued = True
        return {"ok": True}
    except KeyError as exc:
        raise HTTPException(404, "Unknown run") from exc
    except (ValueError, RuntimeError) as exc:
        raise HTTPException(409, str(exc)) from exc
    finally:
        if not queued:
            gate.release()


@router.websocket("/api/watch")
async def watch(socket: WebSocket):
    if socket.headers.get("origin") not in {
        "http://127.0.0.1:8765",
        "http://localhost:8765",
        "http://127.0.0.1:5173",
        "http://localhost:5173",
    }:
        await socket.close(code=1008)
        return
    await socket.accept()
    previous = None
    try:
        while True:
            current = {r["id"]: r["tick"] for r in await run_in_threadpool(recent)}
            if previous is not None:
                for run, tick in current.items():
                    if previous.get(run) != tick:
                        await socket.send_json({"id": run, "tick": tick})
            previous = current
            try:
                await asyncio.wait_for(socket.receive_text(), timeout=1)
                break
            except TimeoutError:
                pass
    except (WebSocketDisconnect, OSError):
        return


class Fork(Record):
    change: StockChange | None = None
    tick: int = Field(ge=0, le=87600)


@router.post("/api/runs/{uid}/fork")
def fork(uid: UUID, request: Fork):
    try:
        with Store(DSN) as db:
            spec, _ = db.load(str(uid))
            if spec.get("version") != VERSION:
                raise HTTPException(409, "Fork requires a compatible runtime")
            return {"id": db.fork(str(uid), request.tick, request.change)}
    except ValueError as exc:
        raise HTTPException(
            422,
            "Invalid checkpoint or intervention. Choose an earlier hour and a known site without an existing change.",
        ) from exc
    except KeyError as exc:
        raise HTTPException(404, "Checkpoint not found") from exc


def evidence_checkpoint(uid: UUID):
    try:
        with Store(DSN, readonly=True) as db:
            config, state = db.load(str(uid))
            if "experiment" not in config:
                raise KeyError(uid)
            return config, state
    except KeyError as exc:
        raise HTTPException(404, "Unknown run") from exc


@router.get("/api/runs/{uid}/metrics")
def metrics(uid: UUID):
    from genesis import report

    _, state = evidence_checkpoint(uid)
    with Store(DSN, readonly=True) as db:
        return report.metrics(
            state, db.events(str(uid), through=state["tick"], compact=True)
        )


@router.get("/api/runs/{uid}/export/{kind}")
def download(uid: UUID, kind: Literal["json", "csv", "markdown"]):
    import json
    from itertools import batched

    from fastapi.responses import StreamingResponse

    from genesis import report

    config, state = evidence_checkpoint(uid)

    def stream():
        # Pin all reads to one committed prefix even while the worker advances.
        with Store(DSN, readonly=True) as db:
            events = db.events(str(uid), through=state["tick"], compact=kind != "json")
            if kind == "markdown":
                yield report.markdown(str(uid), config, state, events)
            elif kind == "csv":
                shared = bool(state.get("atlas"))
                yield report.csv_events([], shared=shared)
                for batch in batched(events, 256):
                    yield report.csv_events(list(batch), shared=shared, header=False)
            else:
                yield (
                    json.dumps(
                        {"id": str(uid), "config": config, "state": state},
                        allow_nan=False,
                    )[:-1]
                    + ',"events":['
                )
                for i, batch in enumerate(batched(events, 64)):
                    yield ("," if i else "") + json.dumps(batch, allow_nan=False)[1:-1]
                yield "]}"

    ext = "md" if kind == "markdown" else kind
    return StreamingResponse(
        stream(),
        media_type={
            "json": "application/json",
            "csv": "text/csv",
            "markdown": "text/markdown",
        }[kind],
        headers={
            "Content-Disposition": f'attachment; filename="{uid}.{ext}"',
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.get("/api/runs/{uid}/periods/{days}")
def periods(uid: UUID, days: int):
    from fastapi.responses import StreamingResponse

    from genesis.periods import generate

    if days not in (1, 7):
        raise HTTPException(422, "Choose daily or weekly reports")
    try:
        with Store(DSN, readonly=True) as db:
            _, state = db.load(str(uid))
            if state["tick"] < days * 24:
                raise HTTPException(409, "No complete period yet")
    except KeyError as exc:
        raise HTTPException(404, "Unknown run") from exc

    def stream():
        with Store(DSN, readonly=True) as db:
            yield from generate(db, str(uid), days)

    return StreamingResponse(
        stream(),
        media_type="text/markdown",
        headers={
            "Content-Disposition": f'attachment; filename="{uid}-{days}d.md"',
            "X-Content-Type-Options": "nosniff",
        },
    )
