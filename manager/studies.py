"""Compile matched study arms into ordinary, immutable Island configurations."""

from collections import Counter
from math import ceil
from random import Random
from time import time
from typing import Annotated, Literal

from pydantic import Field, model_validator

from genesis import agency, generations
from genesis.world import Experiment, Geography, Record, Short

from . import native
from .registry import GEMMA, GRANITE, MUNIN, REGISTRY

# Adding a registry entry must never alter an existing experiment.
SHARED_MODELS = ("llama3.2:1b", "qwen3:8b", "ministral-3:8b", MUNIN)
INTERNATIONAL = dict.fromkeys((*SHARED_MODELS, "gpt-oss:20b"), 4)
GRANITE_STUDY = dict.fromkeys((*SHARED_MODELS, GRANITE), 4)
GEMMA_STUDY = dict.fromkeys((*SHARED_MODELS, GEMMA), 4)
TEMPLATES = {
    "001": ("Baseline", {"gpt-oss:20b": 20}),
    "002": ("The Intelligence Gap · International Edition", INTERNATIONAL),
    "002B": ("International Edition · Granite", GRANITE_STUDY),
    "002B-smoke": ("Granite · Mixed-model smoke test", dict.fromkeys(GRANITE_STUDY, 1)),
    "002C": ("International Edition · Gemma 3", GEMMA_STUDY),
    "002C-smoke": ("Gemma 3 · Mixed-model smoke test", dict.fromkeys(GEMMA_STUDY, 1)),
    "003": ("European Comparison", {"ministral-3:8b": 10, MUNIN: 10}),
    "004": ("Parallel Civilizations", INTERNATIONAL),
    "006N": (
        "Families and Legacy · 200 years",
        {**dict.fromkeys(SHARED_MODELS, 20), GEMMA: 10, GRANITE: 10},
    ),
    "006M": (
        "Civilizations and Diplomacy · 200 years",
        {**dict.fromkeys(SHARED_MODELS, 20), GEMMA: 10, GRANITE: 10},
    ),
    "006L": (
        "Mixed Islands and Mutual Aid · 200 years",
        {**dict.fromkeys(SHARED_MODELS, 20), GEMMA: 10, GRANITE: 10},
    ),
    "006K": (
        "Resource Choices · 200 years",
        {**dict.fromkeys(SHARED_MODELS, 20), GEMMA: 10, GRANITE: 10},
    ),
    "006J": (
        "Civilization and Scarcity · 200 years",
        {**dict.fromkeys(SHARED_MODELS, 20), GEMMA: 10, GRANITE: 10},
    ),
    "006I": (
        "Learning and Cooperation · 200 years",
        {**dict.fromkeys(SHARED_MODELS, 20), GEMMA: 10, GRANITE: 10},
    ),
    "006H": (
        "The Living World · Mixed Island E",
        {**dict.fromkeys(SHARED_MODELS, 20), GEMMA: 10, GRANITE: 10},
    ),
    "006G": ("The Living World · 200 years", dict.fromkeys(GEMMA_STUDY, 20)),
    "006F": ("The Will to Live · 200 years", dict.fromkeys(GEMMA_STUDY, 20)),
    "006E": ("The Five Civilizations · 200 years", dict.fromkeys(GEMMA_STUDY, 20)),
    "006D": ("The Five Civilizations · Generations", dict.fromkeys(GEMMA_STUDY, 20)),
    "006C": (
        "The Five Civilizations · Survival and well-being",
        dict.fromkeys(GEMMA_STUDY, 20),
    ),
    "006B": (
        "The Five Civilizations · Social development",
        dict.fromkeys(GEMMA_STUDY, 20),
    ),
    "006": ("The Five Civilizations", dict.fromkeys(INTERNATIONAL, 20)),
    "005": ("Model Crossover", INTERNATIONAL),
    "smoke": ("Mixed-model smoke test", dict.fromkeys(INTERNATIONAL, 1)),
}
# Design records only. There is deliberately no remote provider or launch route.
FUTURE = {
    "The Outsider": {"local": 19, "external": 1},
    "The Rivals": {"local": 18, "external": 2},
}
Model = Annotated[str, Field(pattern=r"^[A-Za-z0-9._:/-]{1,100}$")]
Seed = Annotated[int, Field(ge=-(2**53 - 1), le=2**53 - 1)]


class Study(Record):
    template: Literal[
        "001",
        "002",
        "002B",
        "002B-smoke",
        "002C",
        "002C-smoke",
        "003",
        "004",
        "005",
        "006",
        "006B",
        "006C",
        "006D",
        "006E",
        "006F",
        "006G",
        "006H",
        "006I",
        "006J",
        "006K",
        "006L",
        "006M",
        "006N",
        "smoke",
    ]
    islands: list[Model] | None = Field(default=None, min_length=2, max_length=8)
    inhabitants: int = Field(default=20, ge=1, le=50)
    geography: Geography | None = None
    groups: dict[Model, Annotated[int, Field(ge=1, le=100)]] | None = Field(
        default=None, min_length=1, max_length=20
    )
    reviewed_versions: dict[Model, Short] | None = Field(default=None, max_length=21)
    seed: Seed = 41
    assignment_seed: Seed = 41
    language: Short = "English"
    duration_hours: int = Field(default=24, ge=1, le=87600)
    decision_interval: int = Field(default=4, ge=1, le=24)
    context_limit: int = Field(default=4096, ge=4096, le=32768)
    max_tokens: int | None = Field(default=None, ge=4096, le=2**53 - 1)
    memory_limit_gib: int | None = Field(default=None, ge=1, le=1024)
    keep_alive_seconds: int = Field(default=300, ge=0, le=3600)
    concurrency: int = Field(default=1, ge=1, le=4)
    reasoning: Literal["off", "low", "medium", "high"] = "off"
    observer_model: Model | None = None
    deadline: int | None = Field(default=None, ge=1, le=2**53 - 1)

    @model_validator(mode="after")
    def limits(self):
        if self.template == "006E":
            if "duration_hours" not in self.model_fields_set:
                self.duration_hours = generations.EXTENDED_HOURS
            if self.duration_hours != generations.EXTENDED_HOURS:
                raise ValueError("006E requires 800 hours for 200 biological years")
        if self.template in (
            "006F",
            "006G",
            "006H",
            "006I",
            "006J",
            "006K",
            "006L",
            "006M",
            "006N",
        ):
            if "duration_hours" not in self.model_fields_set:
                self.duration_hours = agency.HOURS
            if (
                self.duration_hours != agency.HOURS
                or self.decision_interval != agency.INTERVAL
            ):
                raise ValueError(
                    f"{self.template} requires 24,000 hours and four-hour rounds"
                )
            if self.geography is None:
                self.geography = Geography(growth=True, aging_days=agency.DAYS)
            if not self.geography.growth or self.geography.aging_days != agency.DAYS:
                raise ValueError(
                    f"{self.template} requires growth and five days per biological year"
                )
        elif self.template in generations.STUDIES:
            if self.geography is None:
                self.geography = Geography(growth=True, aging_days=1)
            if not self.geography.growth or self.geography.aging_days != 1:
                raise ValueError(
                    "006D and 006E use growth and six biological years per simulated day"
                )
        groups = self.groups or TEMPLATES[self.template][1]
        size = sum(groups.values())
        if self.template in {"006", "006B", "006C", *generations.STUDIES}:
            if self.groups:
                raise ValueError("Use ordered island assignments")
            if self.template in (
                "006H",
                "006I",
                "006J",
                "006K",
                "006L",
                "006M",
                "006N",
            ):
                if self.inhabitants != 20 or (
                    self.islands is not None and self.islands != list(GEMMA_STUDY)
                ):
                    raise ValueError(
                        f"{self.template} requires the five original 006G islands with 20 founders each"
                    )
                size = 100
            else:
                size = (
                    len(self.islands or TEMPLATES[self.template][1]) * self.inhabitants
                )
            if size > (self.geography or Geography()).limit:
                raise ValueError("Population exceeds cap")
        elif self.islands or self.geography or self.duration_hours > 8760:
            raise ValueError("Invalid study settings")
        if size > 100 or (self.template == "005" and max(groups.values()) * 2 > size):
            raise ValueError("Require at most 100 adults and no majority for crossover")
        if self.max_tokens and self.max_tokens < self.context_limit * size:
            raise ValueError("Budget must cover a complete round")
        if self.deadline and self.deadline <= time():
            raise ValueError("Choose a future stopping time")
        return self


def allocations(request: Study) -> list[dict[str, str]]:
    if request.template in {"006L", "006M", "006N"}:
        # Keep the founder order (and therefore map, names and personalities) fixed.
        arm = {}
        for i, island in enumerate("ABCDE"):
            slots = [f"a{20 * i + j:03}" for j in range(1, 21)]
            pool = [
                model
                for model, total in TEMPLATES["006L"][1].items()
                for _ in range(total // 5)
            ]
            if island == "D":
                for key in slots[:3]:  # Val, Finn, Gus
                    arm[key] = MUNIN
                    pool.remove(MUNIN)
                slots = slots[3:]
            Random(f"006L:{island}:{request.assignment_seed}").shuffle(pool)
            arm.update(zip(slots, pool, strict=True))
        return [arm]
    if request.template in ("006H", "006I", "006J", "006K"):
        # Keep the exact 006G founder order and avoid assigning one model to a
        # contiguous block of personality slots. This RNG never advances the world.
        (arm,) = allocations(request.model_copy(update={"template": "006G"}))
        slots = [k for k, model in arm.items() if model == GEMMA]
        for key in Random(f"006H:E:{request.assignment_seed}").sample(slots, 10):
            arm[key] = GRANITE
        return [arm]
    groups = request.groups or TEMPLATES[request.template][1]
    if request.template in {"006", "006B", "006C", *generations.STUDIES}:
        return [
            {
                f"a{i + 1:03}": name
                for i, name in enumerate(
                    name
                    for name in (request.islands or TEMPLATES[request.template][1])
                    for _ in range(request.inhabitants)
                )
            }
        ]
    actors = [f"a{i + 1:03}" for i in range(sum(groups.values()))]
    Random(f"assignment:{request.assignment_seed}").shuffle(actors)
    if request.template == "004":
        return [dict.fromkeys(actors, name) for name in sorted(groups)]
    labels = [name for name in sorted(groups) for _ in range(groups[name])]
    arms = [dict(zip(actors, labels, strict=True))]
    if request.template == "005":
        # Each contiguous block moves by at least its own length.
        n = max(groups.values())
        arms.append(dict(zip(actors, labels[n:] + labels[:n], strict=True)))
    return arms


def qualify(names: set[str]) -> tuple[dict[str, str], dict[str, float]]:
    from .server import settings

    return _qualify(names, native.inventory(), settings())


def _qualify(names, host, data):
    installed = {row["name"]: row for row in host["models"]}
    digests = {}
    latency = {}
    problems = []
    for name in sorted(names):
        if name.startswith("provider:"):
            problems.append(
                f"{name} is reserved for provider aliases. Use a local Ollama tag"
            )
            continue
        row = installed.get(name, {})
        digest = row.get("digest")
        stats = data.get("benchmarks", {}).get(name, {})
        if name == MUNIN and (
            not digest or data.get("verified_munin_digest") != digest
        ):
            problems.append(f"{name} needs a provenance-verified local conversion")
        elif not digest or "cloud" in name.lower():
            problems.append(f"{name} missing locally")
        elif name in REGISTRY and name != MUNIN and digest != REGISTRY[name]["version"]:
            problems.append(f"{name} differs from the verified registry version")
        elif (
            stats.get("digest") != digest
            or stats.get("trials", 0) < 2
            or not stats.get("accepted")
            or not stats.get("latency_ms")
        ):
            problems.append(
                f"{name} needs a successful repeated benchmark for this version"
            )
        else:
            digests[name] = digest
            latency[name] = stats["latency_ms"]
    if problems:
        raise RuntimeError(". ".join(problems))
    return digests, latency


def compile_study(request: Study, base: Experiment):
    arms = allocations(request)
    names = {name for arm in arms for name in arm.values()}
    if request.observer_model:
        names.add(request.observer_model)
    digests, latency = qualify(names)
    if request.reviewed_versions is not None and digests != request.reviewed_versions:
        raise RuntimeError(
            "A model changed. Check the revised versions before creating this study."
        )
    output = []
    for i, arm in enumerate(arms, 1):
        label = TEMPLATES[request.template][0]
        if request.groups and request.groups != TEMPLATES[request.template][1]:
            label += " · custom"
        counts = Counter(arm.values())
        rounds = ceil(request.duration_hours / request.decision_interval)
        estimate = ceil(
            rounds * sum(latency[name] * n for name, n in counts.items()) / 1000
        )
        options = request.model_dump(
            exclude={
                "islands",
                "inhabitants",
                "groups",
                "template",
                "reviewed_versions",
            }
        )
        if request.template in {"006", "006B", "006C", *generations.STUDIES}:
            from genesis.archipelago import generate

            options.update(generate(request, arm))
        config = Experiment.model_validate(
            {
                **base.model_dump(),
                "study": f"international-v1/{request.template}",
                "name": f"{request.template} · {label}"
                + (f" · {i}" if len(arms) > 1 else ""),
                "hypothesis": "How do observed outcomes vary with assignment under common Island rules?",
                "population": len(arm),
                "profiles": {},
                "assignments": arm,
                "model": arm["a001"],
                "model_digests": {
                    k: digests[k]
                    for k in digests
                    if k in counts or k == request.observer_model
                },
                "max_decisions": request.duration_hours * len(arm),
                "record_responses": True,
                "react_to_messages": request.template
                in {"006B", "006C", *generations.STUDIES},
                "institutions": True,
                "storehouses": True,
                "timeout_seconds": 180,
                **options,
            }
        )
        output.append((config, estimate))
    return output


def checklist(
    host: dict, data: dict, *, template: Literal["002", "002B", "002C"] = "002"
) -> list[dict]:
    """Read the existing status snapshot only. Never load or switch models."""
    installed = {row["name"]: row for row in host["models"]}
    checks = []
    for name in TEMPLATES[template][1]:
        problem = None
        if not host.get("running"):
            problem = "Start local Ollama to check this model"
        else:
            try:
                _qualify({name}, host, data)
            except RuntimeError as exc:
                problem = str(exc).removeprefix(name + " ")
        # Munin's published size describes the source, not the local GGUF.
        size = installed.get(name, {}).get("size")
        if not size and name != MUNIN:
            size = REGISTRY[name]["size"]
        required = native.session_memory(size) + 2 * native.GIB if size else None
        fits = None
        if (
            required
            and host.get("available")
            and host.get("pressure") is not None
            and host.get("swap_used") is not None
        ):
            fits = host["pressure"] == 1 and host["available"] >= required
        checks.append(
            {"name": name, "problem": problem, "required": required, "fits": fits}
        )
    return checks
