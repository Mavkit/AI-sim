"""Native study inference. The engine alone schedules and settles agent actions."""

import json
import logging
import os
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from pathlib import Path
from tempfile import NamedTemporaryFile
from time import sleep, time

import httpx

from . import ecology, generations
from .coordination import exclusive_inference
from .gateway import PROMPT_VERSION, GatewayError
from .world import Experiment

GIB = 1024**3
PENDING = Path(__file__).resolve().parents[1] / ".genesis" / "pending"
API = "http://127.0.0.1:11434/api/"
Answer = tuple[str, dict] | GatewayError


def _inventory():
    try:
        from manager.native import inventory
    except ImportError as exc:
        raise RuntimeError(
            "Study inference requires the native GENESIS manager."
        ) from exc
    return inventory()


def _resident() -> dict[str, dict]:
    try:
        response = httpx.get(API + "ps", timeout=3, trust_env=False)
        response.raise_for_status()
        rows = response.json()["models"]
        if not isinstance(rows, list) or any(
            type(r["size"]) is not int or r["size"] <= 0 for r in rows
        ):
            raise ValueError
        return {r["name"]: r for r in rows}
    except (httpx.HTTPError, KeyError, TypeError, ValueError) as exc:
        raise RuntimeError("Cannot measure loaded Ollama models.") from exc


def _unload(name: str):
    try:
        response = httpx.post(
            API + "generate",
            json={"model": name, "keep_alive": 0, "stream": False},
            timeout=30,
            trust_env=False,
        )
        response.raise_for_status()
    except httpx.HTTPError as exc:
        raise RuntimeError("Cannot unload previous model.") from exc


def _key(value) -> str:
    return sha256(
        json.dumps(value, sort_keys=True, allow_nan=False).encode()
    ).hexdigest()


def _validate(host, loaded, digests):
    inventory = {row["name"]: row for row in host["models"]}
    for name, digest in digests.items():
        if (
            not digest
            or inventory.get(name, {}).get("digest") != digest
            or (name in loaded and loaded[name].get("digest") != digest)
        ):
            raise RuntimeError(f"Study model absent or changed: {name}")
    if (
        host["pressure"] != 1
        or host["swap_used"] is None
        or host["available"] < 2 * GIB
    ):
        raise RuntimeError("Insufficient or unknown native memory headroom.")
    return inventory


class CapacityError(RuntimeError):
    """The configured context cannot fit in the currently available memory."""


def _capacity(
    name, host, loaded, inventory, memory_limit_gib, context_limit, concurrency, peak
):
    free = host["available"] - 2 * GIB
    if memory_limit_gib:
        other = sum(row["size"] for key, row in loaded.items() if key != name)
        cap = memory_limit_gib * GIB - other
    else:
        cap = host["ram"]
    resident = loaded.get(name, {}).get("size", 0)
    required = max(inventory[name]["required"], peak, resident)
    # Budget 2 GiB per extra 4k context slot above the inventory's base allowance.
    for width in range(concurrency, 0, -1):
        extra = max(0, width * context_limit - 4096) * 2 * GIB // 4096
        estimate = required + extra
        if estimate <= cap and estimate - resident <= free:
            return width
    raise CapacityError(f"Insufficient memory for {name} at this context limit.")


def check_observer(name: str, digest: str, memory_limit_gib: int | None):
    """Check one independent 4k observer context with the same headroom policy."""
    host, loaded = _inventory(), _resident()
    inventory = _validate(host, loaded, {name: digest})
    _capacity(name, host, loaded, inventory, memory_limit_gib, 4096, 1, 0)


class Scheduler:
    def __init__(self, config: Experiment, run_id: str | None):
        self.config = config
        # Long 006E histories need room for both the observation and response.
        # Do not expand the reservation on a token-budgeted run.
        self.context_window = config.context_limit
        if config.study in generations.DIALOGUE_STUDIES and config.max_tokens is None:
            self.context_window = max(self.context_window, 6144)
        self.names = {
            config.assignments.get(f"a{i + 1:03}", config.model)
            for i in range(config.population)
        }
        if not all(config.model_digests.get(name) for name in self.names):
            raise ValueError("All study models require pinned digests.")
        self.path = PENDING / (_key(str(run_id)) + ".json") if run_id else None
        self.cancelled = None
        self.previous = None
        self.initial_swap = None
        self.peaks = {}

    def committed(self):
        if self.path:
            self.path.unlink(missing_ok=True)

    def _save(self, key: str, answers: dict, failures: dict):
        if not self.path:
            return
        self.path.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
        with NamedTemporaryFile("w", dir=self.path.parent, delete=False) as f:
            json.dump(
                {"key": key, "answers": answers, "failures": failures},
                f,
                allow_nan=False,
            )
            f.flush()
            os.fsync(f.fileno())
        os.replace(f.name, self.path)

    def _check(self, host, loaded):
        inventory = _validate(
            host, loaded, {n: self.config.model_digests[n] for n in self.names}
        )
        if self.initial_swap is None:
            self.initial_swap = host["swap_used"]
        if host["swap_used"] - self.initial_swap >= GIB:
            raise RuntimeError("Swap increased by at least 1 GiB during inference.")
        return inventory

    def _capacity(self, name: str, host, loaded, window=None):
        inventory = self._check(host, loaded)
        config = self.config
        return _capacity(
            name,
            host,
            loaded,
            inventory,
            config.memory_limit_gib,
            window or self.context_window,
            1 if window else config.concurrency,
            self.peaks.get(name, 0),
        )

    def _admit(self, name, loaded, released):
        try:
            return self._capacity(name, _inventory(), loaded), loaded
        except CapacityError:
            # Ollama can report only a fraction of a mapped model's memory.
            # Check again from cold without relaxing any admission limits.
            if name in loaded:
                _unload(name)
            elif not released:
                raise
            for _ in range(5):
                sleep(0.5)
                if self.config.deadline and time() >= self.config.deadline:
                    raise RuntimeError("Study deadline reached.") from None
                loaded = _resident()
                if name not in loaded:
                    try:
                        return self._capacity(name, _inventory(), loaded), loaded
                    except CapacityError:
                        continue
            raise

    @exclusive_inference()
    def release(self):
        if self.previous and self.previous in _resident():
            _unload(self.previous)
        self.previous = None

    @exclusive_inference()
    def batch(self, requests, decide) -> list[Answer]:
        config = self.config
        key = _key([PROMPT_VERSION, config.model_dump(), requests])
        saved = {}
        failures = {}
        if self.path and self.path.exists():
            journal = json.loads(self.path.read_text())
            if journal["key"] == key:
                saved = journal["answers"]
                failures = journal.get("failures", {})
        groups = {}
        results = {}
        for i, (context, _) in enumerate(requests):
            name = config.model_for(context["id"])
            if str(i) in saved:
                raw, usage = saved[str(i)]
                results[i] = (raw, usage)
            else:
                groups.setdefault(name, []).append(i)

        loaded = _resident()
        inventory = self._check(_inventory(), loaded)

        civic = config.study in ecology.CIVIC_STUDIES and config.max_tokens is None
        boosts = {}

        def invoke(i):
            try:
                if i in boosts:
                    # This request is alone in its wave. Keep the admitted base
                    # context if there is no room for a larger one.
                    window = self.context_window
                    host = _inventory()
                    for candidate in (12288, 8192):
                        if candidate <= window or (candidate > 8192 and boosts[i] == 1):
                            continue
                        try:
                            self._capacity(name, host, loaded, candidate)
                        except CapacityError:
                            continue
                        window = candidate
                        break
                    return decide(
                        *requests[i],
                        recovery={
                            "num_ctx": window,
                            "num_predict": 512 * (1 + boosts[i]),
                        },
                    )
                return decide(*requests[i])
            except GatewayError as exc:
                return exc

        # Keep resident groups first, then load the largest cold group while
        # headroom is highest. Settlement order remains independent of loading.
        def priority(name):
            return (
                name not in loaded,
                -inventory[name]["required"] if config.geography else 0,
            )

        for name in sorted(groups, key=priority):
            released = bool(
                self.previous and self.previous != name and self.previous in loaded
            )
            if released:
                _unload(self.previous)
                loaded = _resident()
            self.previous = name
            indices = groups[name]
            # Retry only missing decisions after the other calls for this
            # model. Each wave still checks cancellation, deadline and capacity.
            retries = {}
            while indices:
                if self.cancelled and self.cancelled():
                    raise RuntimeError(
                        "Stopped between calls. Saved responses are retained for resume."
                    )
                if config.deadline and time() >= config.deadline:
                    raise RuntimeError("Study deadline reached.")
                width, loaded = self._admit(name, loaded, released)
                released = False
                # Warm up serially, then size parallel waves from the measured footprint.
                if name not in loaded:
                    width = 1
                for offset, index in enumerate(indices[:width]):
                    if index in boosts:
                        width = max(1, offset)
                        break
                wave, indices = indices[:width], indices[width:]
                if len(wave) == 1:
                    answers = [invoke(wave[0])]
                else:
                    with ThreadPoolExecutor(max_workers=len(wave)) as pool:
                        answers = list(pool.map(invoke, wave))
                cold = name not in loaded
                loaded = _resident()
                host = _inventory()
                size = loaded.get(name, {}).get("size")
                if size:
                    self.peaks[name] = max(size, self.peaks.get(name, 0))
                for index, answer in zip(wave, answers, strict=True):
                    if isinstance(answer, GatewayError):
                        failures[str(index)] = failures.get(str(index), 0) + max(
                            1, answer.attempts
                        )
                        if config.study in generations.DIALOGUE_STUDIES:
                            logging.getLogger(__name__).warning(
                                "%s hour %s actor %s model %s failed after %s ms: %s",
                                config.study,
                                requests[index][0]["hour"],
                                requests[index][0]["id"],
                                name,
                                answer.latency_ms,
                                answer,
                            )
                            retryable = answer.attempts == 1 or (
                                civic and answer.attempts == 2
                            )
                            if retries.get(index, 0) < 2 and retryable:
                                if civic and answer.truncated:
                                    boosts[index] = boosts.get(index, 0) + 1
                                retries[index] = retries.get(index, 0) + 1
                                indices.append(index)
                        results[index] = answer
                        continue
                    raw, usage = answer
                    telemetry = {
                        **usage,
                        "prior_failures": failures.get(str(index), 0),
                        "memory": size,
                        "swap_used": host["swap_used"],
                        "pressure": host["pressure"],
                        "cold": cold,
                        "digest": config.model_digests[name],
                        **(
                            {
                                "quantization": next(
                                    (
                                        row.get("quantization")
                                        for row in host["models"]
                                        if row["name"] == name
                                    ),
                                    None,
                                )
                            }
                            if config.geography
                            else {}
                        ),
                    }
                    results[index] = saved[str(index)] = (raw, telemetry)
                self._check(host, loaded)
                self._save(key, saved, failures)
                if (
                    config.memory_limit_gib
                    and sum(r["size"] for r in loaded.values())
                    > config.memory_limit_gib * GIB
                ):
                    if size:
                        _unload(name)
                    raise RuntimeError(
                        "Measured model memory exceeded the study limit."
                    )
        return [results[i] for i in range(len(requests))]
