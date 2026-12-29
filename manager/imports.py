"""Explicit metadata checks and local-only model creation under the manager gate."""

import hashlib
import json
import math
import re
from pathlib import Path

import httpx

from . import native
from .registry import MUNIN, REGISTRY

STAGING = Path(__file__).resolve().parents[1] / ".genesis/imports"
TAG = re.compile(
    r"([a-z0-9][a-z0-9_-]*/)?([a-z0-9][a-z0-9._-]*):([a-zA-Z0-9][a-zA-Z0-9._-]*)"
)


def validate(name: str):
    tag = TAG.fullmatch(name)
    if (
        not tag
        or tag[1] == "library/"
        or (name.lower() in REGISTRY and name.lower() != name)
        or not native._valid(name)
    ):
        raise ValueError("Use a local model:tag or publisher/model:tag.")
    return tag


def manifest(name: str) -> dict:
    if name.lower() == MUNIN:
        raise ValueError("Munin needs a verified local conversion. See docs/models.md.")
    namespace, model, tag = validate(name).groups()
    path = f"{namespace or 'library/'}{model}/manifests/{tag}"
    try:
        response = httpx.get(
            f"https://registry.ollama.ai/v2/{path}", timeout=8, trust_env=False
        )
        response.raise_for_status()
        body = response.json()
        layers = body["layers"]
        sizes = [row["size"] for row in [*layers, body["config"]]]
        if not any(
            row["mediaType"] == "application/vnd.ollama.image.model" for row in layers
        ):
            raise ValueError
        if not all(type(n) is int and n > 0 for n in sizes):
            raise ValueError
    except (httpx.HTTPError, KeyError, TypeError, ValueError, RecursionError) as exc:
        raise RuntimeError(
            "Could not verify an Ollama registry manifest with local weights."
        ) from exc
    return {"size": sum(sizes), "digest": hashlib.sha256(response.content).hexdigest()}


def check_space(host: dict, size: int, budget: int | None):
    if not host["running"]:
        raise RuntimeError("Start Ollama first.")
    if size + native.GIB > host["disk_free"]:
        raise RuntimeError("Insufficient free disk space including the 1 GiB reserve.")
    if budget is not None and host["disk_used"] + size > budget * native.GIB:
        raise RuntimeError("This model would exceed the configured model disk limit.")


def preview(name: str, budget: int | None) -> dict:
    validate(name)
    host = native.inventory()
    if any(row["name"].lower() == name.lower() for row in host["models"]):
        raise ValueError("Model already installed. Choose another tag.")
    result = manifest(name)
    if name in REGISTRY and result["digest"] != REGISTRY[name]["version"]:
        raise ValueError(
            "This tag has changed since catalog verification. Review its revision first."
        )
    check_space(host, result["size"], budget)
    # Pulling to disk does not allocate a model context. Loading remains guarded.
    return {
        **result,
        "storage_only": result["size"] * 1.25 + 4 * native.GIB > host["available"]
        or host.get("pressure") not in (None, 1),
    }


def parse(text: str) -> tuple[str, dict]:
    """Accept an auditable Modelfile subset. Never execute or pass text to a shell."""
    base = ""
    fields = {}
    limits = {"temperature": (0, 2), "top_p": (0, 1), "repeat_penalty": (0, 4)}
    for line in text.splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        directive, _, value = line.strip().partition(" ")
        key = directive.lower()
        value = value.strip()
        if not value:
            raise ValueError("Missing Modelfile value.")
        if key == "from" and not base:
            base = value
        elif key in {"template", "system", "license"} and key not in fields:
            fields[key] = value
        elif key == "parameter" and value.partition(" ")[0] in limits:
            key, _, raw = value.partition(" ")
            number = float(raw)
            low, high = limits[key]
            if not math.isfinite(number) or not low <= number <= high:
                raise ValueError("Parameter out of range.")
            fields.setdefault("parameters", {})[key] = number
        else:
            raise ValueError(
                "Unsupported or duplicate Modelfile directive. See docs/models.md."
            )
    if not base:
        raise ValueError("A FROM directive is required.")
    return base, fields


def create(name: str, text: str, budget: int | None) -> dict:
    validate(name)
    base, fields = parse(text)
    host = native.inventory()
    installed = {row["name"]: row for row in host["models"]}
    if name.lower() in {key.lower() for key in installed} or (
        name.lower() in REGISTRY and name != MUNIN
    ):
        raise ValueError("Select a new, unreserved local tag.")
    payload = {"model": name, "stream": False, **fields}
    provenance = {
        "base": base,
        "modelfile_sha256": hashlib.sha256(text.encode()).hexdigest(),
    }
    if re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9._-]*\.gguf", base):
        path = STAGING / base
        if STAGING.is_symlink() or path.is_symlink() or not path.is_file():
            raise ValueError("Place a regular GGUF file in .genesis/imports.")
        check_space(host, path.stat().st_size, budget)
        with path.open("rb") as stream:
            if stream.read(4) != b"GGUF":
                raise ValueError("Invalid GGUF header.")
            stream.seek(0)
            digest = "sha256:" + hashlib.file_digest(stream, "sha256").hexdigest()
            stream.seek(0)
            try:
                result = httpx.post(
                    f"http://127.0.0.1:11434/api/blobs/{digest}",
                    content=stream,
                    timeout=600,
                    trust_env=False,
                )
                result.raise_for_status()
            except httpx.HTTPError as exc:
                raise RuntimeError("Failed to stage GGUF in Ollama.") from exc
        payload["files"] = {base: digest}
        provenance["file_digest"] = digest
    elif base in installed and name != MUNIN:
        check_space(host, installed[base]["size"], budget)
        payload["from"] = base
        provenance["base_digest"] = installed[base].get("digest")
    else:
        raise ValueError(
            "Use a staged GGUF filename or installed local model. Munin requires its own converted GGUF."
        )
    with native._api("POST", "create", payload, timeout=600) as response:
        if json.loads(response.read(65536)).get("status") != "success":
            raise RuntimeError("Ollama could not create the model.")
    provenance["digest"] = installed_digest(name)
    return provenance


def installed_digest(name: str) -> str:
    for row in native.inventory()["models"]:
        if row["name"] == name and row.get("digest"):
            return row["digest"]
    raise RuntimeError("The local model digest is unavailable.")
