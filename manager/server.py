"""Single-user local control plane. One privileged operation at a time."""

import json
import subprocess
from pathlib import Path
from typing import Literal

from fastapi import BackgroundTasks, FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import Field
from starlette.middleware.trustedhost import TrustedHostMiddleware

from genesis.__main__ import LocalModels
from genesis.engine import advance
from genesis.store import Store
from genesis.world import Experiment, Record, island

from . import imports, native, studies, trials
from .benchmark import benchmark, recommend
from .registry import MUNIN, REGISTRY

ROOT = Path(__file__).resolve().parents[1]
SETTINGS = ROOT / ".genesis" / "settings.json"
BASE = Experiment.model_validate_json((ROOT / "experiments/island.json").read_text())
AGENTS = list(island(BASE).agents)
ASSIGNMENT_SLOTS = [f"a{i:03}" for i in range(1, 101)]
app = FastAPI(title="GENESIS Observer", version="1")
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1"])
job: dict | None = None
lock = trials.gate
app.include_router(trials.router)


class Command(Record):
    template: trials.Template = "island"
    name: str = Field(default="", max_length=100)
    agent: str | None = None
    agents: list[str] | None = Field(default=None, min_length=1, max_length=100)
    disk_limit: int | None = Field(default=None, ge=1, le=100000)
    digest: str | None = Field(default=None, pattern="^[a-f0-9]{64}$")
    modelfile: str = Field(default="", max_length=16384)


@app.middleware("http")
async def local(request: Request, call_next):
    if trials.READONLY and request.method not in {"GET", "HEAD"}:
        return JSONResponse({"detail": "Observation only"}, 403)
    if request.method != "GET" and (
        request.headers.get("x-genesis") != "1"
        or request.headers.get("origin")
        not in (
            None,
            "http://127.0.0.1:8765",
            "http://localhost:8765",
            "http://localhost:5173",
            "http://127.0.0.1:5173",
        )
    ):
        return JSONResponse({"detail": "Local dashboard required"}, 403)
    response = await call_next(request)
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Cache-Control"] = "no-store"
    return response


def settings() -> dict:
    data = (
        json.loads(SETTINGS.read_text())
        if SETTINGS.exists()
        else {
            "default_model": BASE.model,
            "assignments": BASE.assignments.copy(),
            "benchmarks": {},
        }
    )
    # The original top-level settings remain the Island quick-start profile.
    profiles = data.setdefault("scenario_models", {})
    for key, spec in trials.TEMPLATES.items():
        if key != "island" and key not in profiles:
            profiles[key] = {
                "default_model": data["default_model"],
                "assignments": {
                    k: v
                    for k, v in data["assignments"].items()
                    if k in ASSIGNMENT_SLOTS[: spec.population]
                },
            }
    return data


def save(data: dict) -> None:
    SETTINGS.parent.mkdir(exist_ok=True)
    tmp = SETTINGS.with_suffix(".tmp")
    tmp.write_text(json.dumps(data))
    tmp.replace(SETTINGS)


@app.get("/api/status")
def status():
    host = native.inventory()
    data = settings()
    choices = {
        profile: recommend(host["models"], data["benchmarks"], profile)
        for profile in ("balanced", "performance", "intelligence")
    }
    return {
        **host,
        **data,
        "scenarios": {
            key: {"name": spec.name, "population": spec.population}
            for key, spec in trials.TEMPLATES.items()
        },
        "agents": AGENTS,
        "recommended": choices["balanced"],
        "recommendations": choices,
        "registry": REGISTRY,
        "study_checks": studies.checklist(host, data),
        "gemma_checks": studies.checklist(host, data, template="002C"),
        "granite_checks": studies.checklist(host, data, template="002B"),
        "assignment_slots": ASSIGNMENT_SLOTS,
        "job": job,
        "readonly": trials.READONLY,
        "active": trials.active,
    }


@app.post("/api/preview")
def preview(body: Command):
    try:
        return imports.preview(body.name, settings().get("disk_limit"))
    except (RuntimeError, ValueError) as exc:
        raise HTTPException(422, str(exc)) from exc


def guard_models(config: Experiment):
    if any(
        n.startswith("provider:") for n in (config.model, *config.assignments.values())
    ):
        raise RuntimeError("The dashboard runs native local Ollama models only")
    names = {config.assignments.get(a, config.model) for a in island(config).agents}
    if config.model_digests:
        installed = {
            row["name"]: row.get("digest") for row in native.inventory()["models"]
        }
        if any(
            not installed.get(name) or installed[name] != config.model_digests.get(name)
            for name in names
        ):
            raise RuntimeError("An assigned model is missing or its digest changed.")
        # The study scheduler checks memory at each load, after evicting old models.
        return
    for name in names:
        native.guard(name)
    host = native.inventory()
    if (
        sum(m["required"] for m in host["models"] if m["name"] in names)
        + 2 * native.GIB
        > host["available"]
    ):
        raise RuntimeError("Not enough headroom for the combined model assignments.")


def start_db():
    try:
        subprocess.run(
            [
                "docker",
                "compose",
                "-f",
                "compose.yaml",
                "-f",
                "compose.native.yaml",
                "up",
                "-d",
                "--wait",
                "db",
            ],
            cwd=ROOT,
            check=True,
            timeout=180,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        raise RuntimeError(
            "Cannot start PostgreSQL. Check Docker Desktop and local port 55432."
        ) from exc


def run_hour(data: dict) -> str:
    config = Experiment.model_validate(
        {
            **BASE.model_dump(),
            "model": data["default_model"],
            "assignments": {
                k: v for k, v in data["assignments"].items() if k in AGENTS
            },
        }
    )
    guard_models(config)
    start_db()
    with Store(trials.DSN) as db:
        from genesis.__main__ import VERSION

        world = island(config)
        run = db.create(
            {"experiment": config.model_dump(), "version": VERSION}, world.model_dump()
        )
        with trials.spectator(run) as publish:
            world, events = advance(world, config, LocalModels(config), publish)
            db.commit(run, world.tick, world.model_dump(), events)
        errors = sum(e["outcome"] == "provider_error" for e in events)
        accepted = sum(e["outcome"] == "accepted" for e in events)
        return (
            f"Run {run} · {accepted}/{len(events)} accepted · {errors} provider errors"
        )


def work(action: str, command: Command):
    global job
    assert job is not None
    try:
        data = settings()
        name = command.name
        result = "Complete"
        if action == "install":
            native.install()
            native.start()
        elif action == "start":
            native.start()
        elif action == "run":
            result = run_hour(data)
        elif action == "verify":
            if name != MUNIN or imports.installed_digest(name) != command.digest:
                raise ValueError(
                    "Select the exact installed Munin conversion to attest."
                )
            data["verified_munin_digest"] = command.digest
            save(data)
        elif action == "budget":
            data["disk_limit"] = command.disk_limit
            save(data)
        elif action in ("pull", "import", "delete"):
            if action == "pull":
                verified = imports.preview(name, data.get("disk_limit"))
                if command.digest != verified["digest"]:
                    raise ValueError(
                        "Review and approve this registry revision before downloading."
                    )
                for progress in native.pull(name, verified_size=verified["size"]):
                    job = {**job, **progress}
                if imports.installed_digest(name) != verified["digest"]:
                    raise RuntimeError(
                        "Installed manifest differs from the approved revision. Review before use."
                    )
            elif action == "import":
                record = imports.create(name, command.modelfile, data.get("disk_limit"))
                data.setdefault("imports", {})[name] = record
            else:
                native.delete(name)
                if name == MUNIN:
                    data.pop("verified_munin_digest", None)
                data.get("imports", {}).pop(name, None)
            data["benchmarks"].pop(name, None)
            save(data)
        else:
            native.guard(name)
            if action == "benchmark":
                digest = imports.installed_digest(name)
                scores = benchmark(name)
                if imports.installed_digest(name) != digest:
                    raise RuntimeError("Model changed during the benchmark.")
                data["benchmarks"][name] = {**scores, "digest": digest}
            else:
                profile = data["scenario_models"].get(command.template, data)
                agents = command.agents or ([command.agent] if command.agent else [])
                if not agents:
                    profile.update(default_model=name, assignments={})
                for agent in agents:
                    if name == profile["default_model"]:
                        profile["assignments"].pop(agent, None)
                    else:
                        profile["assignments"][agent] = name
            save(data)
        job = {**job, "status": result, "busy": False}
    except (RuntimeError, ValueError) as exc:
        job = {**job, "status": "Failed", "error": str(exc), "busy": False}
    except Exception as exc:  # noqa: BLE001 - isolate background job and release lock
        job = {**job, "status": "Failed", "error": type(exc).__name__, "busy": False}
    finally:
        lock.release()


@app.post("/api/study-models")
def save_study_models(body: studies.Study):
    if not lock.acquire(False):
        raise HTTPException(409, "Operation in progress")
    try:
        data = settings()
        rows = (
            [(model, body.inhabitants) for model in body.islands]
            if body.islands
            else list((body.groups or studies.TEMPLATES[body.template][1]).items())
        )
        data.setdefault("study_models", {})[body.template] = {
            "rows": rows,
            "observer": body.observer_model or "",
        }
        save(data)
        return {"ok": True}
    finally:
        lock.release()


@app.post("/api/{action}")
def command(
    action: Literal[
        "verify",
        "budget",
        "import",
        "install",
        "start",
        "run",
        "pull",
        "delete",
        "benchmark",
        "assign",
    ],
    body: Command,
    tasks: BackgroundTasks,
):
    global job
    if body.agent is not None and body.agents is not None:
        raise HTTPException(422, "Select either one agent or a group")
    slots = ASSIGNMENT_SLOTS
    if body.template != "island":
        slots = slots[: trials.TEMPLATES[body.template].population]
    if (body.agent is not None and body.agent not in slots) or set(
        body.agents or []
    ) - set(slots):
        raise HTTPException(422, "Unknown agent")
    if action in ("import", "pull", "delete", "benchmark", "assign") and not body.name:
        raise HTTPException(422, "Select a model")
    if not lock.acquire(False):
        raise HTTPException(409, "Operation in progress")
    job = {
        "status": action.capitalize() + " in progress",
        "busy": True,
        "error": None,
        "completed": 0,
        "total": 0,
    }
    tasks.add_task(work, action, body)
    return {"ok": True}


dist = ROOT / "frontend/dist"
if dist.is_dir():
    app.mount("/", StaticFiles(directory=dist, html=True))
