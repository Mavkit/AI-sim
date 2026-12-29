"""Read-only model comparison and isolated, opt-in local commentary."""

import json
from pathlib import Path
from typing import Literal
from uuid import UUID

import psycopg
from fastapi import APIRouter, HTTPException, Query
from pydantic import Field

from genesis.coordination import exclusive_inference
from genesis.gateway import GatewayError, Ollama
from genesis.store import Store
from genesis.world import Record, Short

from .comparison import compare
from .matched import router as matched_router
from .validation import router as validation_router

router = APIRouter()
router.include_router(validation_router)
router.include_router(matched_router)
REPORTS = Path(__file__).resolve().parents[1] / ".genesis" / "reports"


@router.get("/api/runs/{uid}/civilizations")
def civilizations(
    uid: UUID, end: int, q: str = Query("", max_length=100), page: int = Query(0, ge=0)
):
    from . import trials
    from .civilizations import project

    try:
        with Store(trials.DSN, readonly=True) as db:
            _, state = db.load(str(uid), end)
            if not state.get("atlas"):
                raise KeyError(uid)
            _, initial = db.load(str(uid), 0)
            return project(
                initial,
                state,
                db.events(str(uid), through=end, compact=True),
                db.elapsed(str(uid), 0, end),
                q,
                page,
            )
    except KeyError as exc:
        raise HTTPException(404, "Shared checkpoint unavailable") from exc


def measure(uid: UUID, start: int, end: int, dsn: str | None = None, **filters):
    if dsn is None:
        from . import trials

        dsn = trials.DSN

    if start > end:
        raise ValueError("Invalid time range")
    with Store(dsn, readonly=True) as db:
        spec, state = db.load(str(uid), end)
        _, initial = db.load(str(uid), start)
        elapsed = db.elapsed(str(uid), start, end)
        data = compare(
            spec["experiment"],
            initial,
            state,
            db.events(str(uid), after=start, through=end, compact=True),
            elapsed,
            **filters,
        )
        if state.get("atlas") and not filters:
            from .civilizations import project

            data["civilizations"] = project(
                initial,
                state,
                db.events(str(uid), after=start, through=end, compact=True),
                elapsed,
            )["rows"]
    for group in data["groups"]:
        score = spec.get("benchmarks", {}).get(group["model"], {})
        metrics = group["metrics"]
        metrics["probe_goals"] = score.get("quality")
        for key in (
            "planning",
            "memory",
            "negotiation",
            "recovery",
            "personality",
            "social",
        ):
            metrics["probe_" + key] = score.get("probes", {}).get(key)
    return {
        "id": str(uid),
        "study": spec["experiment"].get("study"),
        "filters": filters,
        "memory_limit_gib": spec["experiment"].get("memory_limit_gib"),
        "digests": spec["experiment"].get("model_digests", {}),
        **data,
    }


@router.get("/api/runs/{uid}/comparison")
def comparison(
    uid: UUID,
    end: int = Query(ge=0, le=87600),
    start: int = Query(0, ge=0, le=87600),
    actor: str = "",
    model: str = "",
    developer: str = "",
    lineage: str = "",
    trait: str = "",
    action: str = "",
):
    from . import trials

    try:
        result = measure(
            uid,
            start,
            end,
            actor=actor,
            model=model,
            developer=developer,
            lineage=lineage,
            trait=trait,
            action=action,
        )
    except KeyError as exc:
        raise HTTPException(404, "Checkpoint unavailable") from exc
    except ValueError as exc:
        raise HTTPException(422, "Invalid period") from exc
    return {**result, "readonly": trials.READONLY}


class Request(Record):
    start: int = Field(ge=0, le=87600)
    end: int = Field(ge=1, le=87600)
    model: Short = "gpt-oss:20b"


class Note(Record):
    category: Literal["hypothesis"]
    text: str = Field(min_length=2, max_length=400, pattern=r"^[^?]+\?$")
    citations: list[str] = Field(min_length=1, max_length=4)


class Commentary(Record):
    notes: list[Note] = Field(min_length=1, max_length=3)


OBSERVER_PROMPT = (
    "You design follow-up tests for a simulated island. Return one or two JSON notes, category hypothesis. "
    "Each text MUST be a single open research question ending in a question mark. "
    "Ask about a specific intervention or repeated trial. Do not state results, compare values, "
    "rank groups, or assert a cause. Cite measured keys like G1.inventory. "
    "Engine acceptance is the fraction of legal actions, unrelated to social approval. "
    "Cooperation counts gifts, accepted swaps, deposits and contributions per decision. "
    "Values are per-person means except group size and fractions. No markdown."
)


def observations(facts: dict, groups: dict) -> list[dict]:
    """Keep every factual comparison independent of generated language."""
    rows = []
    for field, label, fraction in [
        ("engine_acceptance_fraction", "Decisions accepted by the engine", True),
        ("cooperation_fraction", "Decisions counted as cooperative", True),
        ("inventory_change", "Mean change in personal items", False),
        ("trades", "Mean completed trades", False),
        ("friends", "Mean reciprocal friendships", False),
        ("ratifications", "Mean institutions founded", False),
        ("offices", "Mean offices held", False),
    ]:
        keys = [f"{key}.{field}" for key in groups if f"{key}.{field}" in facts]
        if not keys:
            continue
        entries = []
        for key in keys:
            value = facts[key]
            formatted = f"{value:.2%}" if fraction else f"{value:g}"
            entries.append(f"{key.split('.')[0]} {formatted}")
        rows.append(
            {
                "category": "observed",
                "text": label + " · " + ", ".join(entries),
                "citations": keys,
            }
        )
    return rows


@exclusive_inference()
def analyze(
    uid: UUID,
    request: Request,
    digest: str | None = None,
    memory_limit_gib: int | None = None,
    dsn: str | None = None,
) -> dict:
    from genesis.scheduler import check_observer

    from .studies import qualify

    if request.start >= request.end:
        raise ValueError("Empty period")
    data = measure(uid, request.start, request.end, dsn)
    if not 1 <= len(data["groups"]) <= 10:
        raise ValueError("Observer supports up to ten model groups per comparison")
    digests, _ = qualify({request.model})
    actual = digests[request.model]
    if digest is not None and digest != actual:
        raise RuntimeError("Observer model changed")
    check_observer(
        request.model, actual, memory_limit_gib or data.get("memory_limit_gib")
    )
    metrics = (
        "inventory",
        "inventory_change",
        "trades",
        "cooperation_fraction",
        "friends",
        "rivalry_starts",
        "memberships",
        "offices",
        "elections_won",
        "ratifications",
        "failures",
        "acceptance_fraction",
        "repeat_rejections",
    )
    facts = {}
    aliases = {}
    for i, group in enumerate(data["groups"], 1):
        key = f"G{i}"
        aliases[key] = group["model"]
        facts[key + ".n"] = group["n"]
        for field in metrics:
            value = group["metrics"][field]
            if value is not None:
                metric = (
                    "engine_acceptance_fraction"
                    if field == "acceptance_fraction"
                    else field
                )
                facts[f"{key}.{metric}"] = value
    for civ, row in data.get("civilizations", {}).items():
        for field in (
            "living",
            "births",
            "deaths",
            "validated",
            "failed",
            "teach",
            "travel",
            "first contacts",
            "contest",
            "cross-origin exchanges",
        ):
            facts[f"origin_{civ}.{field.replace(' ', '_')}"] = row[field]
    prompt = OBSERVER_PROMPT
    if data.get("civilizations"):
        prompt += " Keys starting with origin_ are counts by founding group. Never infer real population characteristics or consciousness."
    observer = Ollama(request.model, timeout=120, system_prompt=prompt)
    observer.options["num_predict"] = 1024
    observer.keep_alive = 0
    if request.model.startswith("gpt-oss:"):
        observer.think = "low"
    schema = Commentary.model_json_schema()
    schema["$defs"]["Note"]["properties"]["citations"]["items"]["enum"] = list(facts)
    raw, usage = observer.decide({"facts": facts}, schema)
    notes = Commentary.model_validate_json(raw)
    if any(set(note.citations) - facts.keys() for note in notes.notes):
        raise ValueError("Unknown citation")
    return {
        "id": str(uid),
        "start": request.start,
        "end": request.end,
        "model": request.model,
        "digest": digests[request.model],
        "prompt_version": "observer-v2",
        "usage": usage,
        "groups": aliases,
        "observed": facts,
        "inventory_friends_pearson": data["inventory_friends_pearson"],
        "notes": [*observations(facts, aliases), *notes.model_dump()["notes"]],
    }


def scheduled(
    run: str,
    tick: int,
    model: str,
    finished: bool,
    digest: str | None = None,
    memory_limit_gib: int | None = None,
    dsn: str | None = None,
):
    """Runs independently after commit. Reports never enter a checkpoint."""
    periods = []
    if tick and tick % 24 == 0:
        periods.append(tick - 24)
    if finished and tick and 0 not in periods:
        periods.append(0)
    failure = None
    for start in periods:
        try:
            uid = UUID(run)
            path = REPORTS / str(uid) / f"{start}-{tick}.json"
            if path.exists():
                continue
            report = analyze(
                uid,
                Request(start=start, end=tick, model=model),
                digest,
                memory_limit_gib,
                dsn,
            )
            path.parent.mkdir(parents=True, exist_ok=True)
            tmp = path.with_suffix(".tmp")
            tmp.write_text(json.dumps(report, allow_nan=False))
            tmp.replace(path)
        except (
            KeyError,
            GatewayError,
            ValueError,
            OSError,
            psycopg.Error,
            RuntimeError,
        ) as exc:
            failure = exc
    if failure is not None:
        raise RuntimeError(
            "Local observer unavailable. Retry from the comparison panel."
        ) from failure


@router.get("/api/runs/{uid}/observer")
def saved(
    uid: UUID, start: int = Query(ge=0, le=87600), end: int = Query(ge=1, le=87600)
):
    path = REPORTS / str(uid) / f"{start}-{end}.json"
    if not path.is_file():
        raise HTTPException(404, "No scheduled report for this period")
    return json.loads(path.read_text())


@router.post("/api/runs/{uid}/observer")
def observer(uid: UUID, request: Request):
    from . import trials

    if not trials.gate.acquire(False):
        raise HTTPException(409, "Pause the experiment before requesting commentary")
    try:
        return analyze(uid, request)
    except KeyError as exc:
        raise HTTPException(404, "Checkpoint or benchmark unavailable") from exc
    except (GatewayError, RuntimeError, ValueError) as exc:
        raise HTTPException(
            422,
            "Check local installation, benchmark and memory. Invalid reports are discarded.",
        ) from exc
    finally:
        trials.gate.release()
