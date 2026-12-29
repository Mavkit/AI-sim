"""Host-only macOS inventory and explicit local Ollama management."""

import json
import os
import platform
import re
import shutil
import subprocess
import time
from collections.abc import Iterator
from contextlib import contextmanager
from functools import lru_cache
from http.client import HTTPConnection, HTTPException, HTTPResponse
from pathlib import Path
from tempfile import TemporaryDirectory

from .registry import MUNIN, REGISTRY

GIB = 1024**3
# Approximate download sizes, not measurements. Prefer actual installed sizes.
CATALOG = {
    "qwen2.5:3b": 1_900_000_000,
    **{name: row["size"] for name, row in REGISTRY.items() if name != MUNIN},
    "qwen2.5:7b": 4_700_000_000,
}
PREFIXES = ("/opt/homebrew/bin/", "/usr/local/bin/")
APP_CLI = "Contents/Resources/ollama"
USER_APP = Path.home() / "Applications/Ollama.app"


def _probe(*args: str) -> str:
    try:
        return subprocess.check_output(
            args, text=True, stderr=subprocess.DEVNULL, timeout=10
        ).strip()
    except (OSError, subprocess.SubprocessError):
        return ""


@lru_cache(maxsize=1)
def _hardware() -> dict:
    if platform.system() != "Darwin":
        raise RuntimeError("Native model management requires macOS.")
    raw = _probe(
        "/usr/sbin/system_profiler", "SPHardwareDataType", "SPDisplaysDataType", "-json"
    )
    try:
        profile = json.loads(raw or "{}")
        hardware = profile.get("SPHardwareDataType", [{}])[0]
        display = profile.get("SPDisplaysDataType", [{}])[0]
    except (ValueError, AttributeError, IndexError, TypeError):
        hardware, display = {}, {}
    cpu = hardware.get("chip_type") or hardware.get("cpu_type") or platform.machine()
    ram = _probe("/usr/sbin/sysctl", "-n", "hw.memsize")
    if not ram.isdecimal():
        match = re.match(r"(\d+) GB", hardware.get("physical_memory", ""))
        ram = int(match[1]) * GIB if match else 0
    return {
        "os": f"macOS {platform.mac_ver()[0]}",
        "apple_silicon": platform.machine() == "arm64" or cpu.startswith("Apple "),
        "cpu": cpu,
        "gpu": display.get("sppci_model", display.get("_name", "Unknown")),
        "ram": int(ram),
    }


def _available() -> int:
    # Estimate reclaimable memory using free and inactive pages, without swap.
    stats = _probe("/usr/bin/vm_stat")
    page = re.search(r"page size of (\d+)", stats)
    pages = re.findall(r"^Pages (?:free|inactive):\s+(\d+)", stats, re.MULTILINE)
    return int(page[1]) * sum(map(int, pages)) if page and len(pages) == 2 else 0


def _binary(name: str) -> str | None:
    paths = [prefix + name for prefix in PREFIXES]
    if name == "ollama":
        paths.extend(
            [
                f"/Applications/Ollama.app/{APP_CLI}",
                str(USER_APP / APP_CLI),
                str(Path.home() / ".local/bin/ollama"),
            ]
        )
    return next(
        (path for path in paths if os.path.isfile(path) and os.access(path, os.X_OK)),
        None,
    )


@contextmanager
def _api(
    method: str, route: str, body: dict | None = None, timeout: float = 2
) -> Iterator[HTTPResponse]:
    # Direct socket to loopback. Never inherit proxies or follow redirects.
    connection = HTTPConnection("127.0.0.1", 11434, timeout=timeout)
    try:
        connection.request(
            method,
            "/api/" + route,
            json.dumps(body) if body else None,
            {"Content-Type": "application/json"},
        )
        with connection.getresponse() as response:
            if response.status != 200:
                raise RuntimeError(f"Ollama returned HTTP {response.status}.")
            yield response
    except (HTTPException, OSError) as exc:
        raise RuntimeError("Cannot reach native Ollama on 127.0.0.1:11434.") from exc
    finally:
        connection.close()


def _valid(name: str) -> bool:
    return (
        isinstance(name, str)
        and "cloud" not in name.lower()
        and bool(re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9._:/-]{0,199}", name))
        and ".." not in name
    )


def _rows() -> dict[str, dict]:
    with _api("GET", "tags") as response:
        try:
            rows = json.loads(response.read(4 * 1024**2))["models"]
            if not isinstance(rows, list):
                raise TypeError
            return {
                row["name"]: row
                for row in rows
                if _valid(row["name"])
                and not row.get("remote_host")
                and not row.get("remote_model")
                and type(row.get("size")) is int
                and row["size"] > 0
            }
        except (KeyError, ValueError, TypeError, RecursionError) as exc:
            raise RuntimeError("Invalid model list from Ollama.") from exc


def _tags() -> dict[str, int]:
    return {name: row["size"] for name, row in _rows().items()}


def _pressure() -> dict:
    level = _probe("/usr/sbin/sysctl", "-n", "kern.memorystatus_vm_pressure_level")
    swap = _probe("/usr/sbin/sysctl", "-n", "vm.swapusage")
    used = re.search(r"used\s*=\s*(\d+(?:\.\d+)?)([KMGT])", swap)
    return {
        "pressure": int(level) if level.isdecimal() else None,
        "swap_used": int(float(used[1]) * 1024 ** (" KMGT".index(used[2])))
        if used
        else None,
    }


def session_memory(size: int) -> int:
    """Conservative estimate for one 4k context, excluding the OS reserve."""
    return (size * 5 + 3) // 4 + 2 * GIB


def inventory() -> dict:
    host = _hardware()
    available = min(host["ram"], _available())
    pressure = _pressure()
    try:
        models = _rows()
        running = True
    except RuntimeError:
        models, running = {}, False

    def describe(name: str, size: int) -> dict:
        # Heuristic for a single 4k-context session. Leave additional OS headroom.
        required = session_memory(size)
        row = models.get(name, {})
        details = row.get("details") or {}
        return {
            "digest": row.get("digest"),
            "architecture": details.get("family"),
            "parameters": details.get("parameter_size"),
            "quantization": details.get("quantization_level"),
            "name": name,
            "size": size,
            "required": required,
            "safe": pressure["pressure"] in (None, 1)
            and required + 2 * GIB <= available,
        }

    return {
        **host,
        **pressure,
        "disk_free": shutil.disk_usage(Path.home()).free,
        "disk_used": sum(row["size"] for row in models.values()),
        "available": available,
        "installed": running or bool(_binary("ollama")),
        "running": running,
        "models": [describe(name, row["size"]) for name, row in models.items()],
        "catalog": [
            describe(n, models.get(n, {}).get("size", s)) for n, s in CATALOG.items()
        ],
    }


def _install_app() -> None:
    """Install a signed release in user space without replacing an existing bundle."""
    if os.path.lexists(USER_APP):
        raise RuntimeError("Existing Ollama.app found. Check it in ~/Applications.")
    USER_APP.parent.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=USER_APP.parent) as temp:
        app = Path(temp) / "Ollama.app"
        archive = Path(temp) / "Ollama.zip"
        commands = [
            [
                "/usr/bin/curl",
                "-q",
                "--fail",
                "--location",
                "--proto",
                "=https",
                "--max-filesize",
                "2000000000",
                "--output",
                str(archive),
                "https://ollama.com/download/Ollama-darwin.zip",
            ],
            ["/usr/bin/ditto", "-x", "-k", str(archive), temp],
            [
                "/usr/bin/codesign",
                "--verify",
                "--deep",
                "--strict",
                '-R=anchor apple generic and certificate leaf[subject.OU] = "3MU9H2V9Y9"',
                str(app),
            ],
            ["/usr/sbin/spctl", "--assess", "--type", "execute", str(app)],
        ]
        for command in commands:
            subprocess.run(
                command,
                check=True,
                timeout=900,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        cli = app / APP_CLI
        if (
            app.is_symlink()
            or not cli.resolve().is_relative_to(app)
            or not cli.is_file()
            or not os.access(cli, os.X_OK)
        ):
            raise RuntimeError("Unexpected Ollama app layout.")
        app.rename(USER_APP)


def install() -> None:
    _hardware()
    if _binary("ollama"):
        return
    brew = _binary("brew")
    try:
        if not brew:
            _install_app()
            return
        subprocess.run(
            [brew, "install", "ollama"],
            check=True,
            timeout=900,
            env={**os.environ, "HOMEBREW_NO_ANALYTICS": "1"},
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        raise RuntimeError("Ollama installation or verification failed.") from exc
    if not _binary("ollama"):
        raise RuntimeError("Could not locate the Ollama executable after install.")


def start() -> None:
    if inventory()["running"]:
        return
    binary = _binary("ollama")
    if not binary:
        raise RuntimeError("Install Ollama first.")
    try:
        process = subprocess.Popen(
            [binary, "serve"],
            env={
                "HOME": os.path.expanduser("~"),
                "PATH": "/usr/bin:/bin:/usr/sbin:/sbin",
                "OLLAMA_HOST": "127.0.0.1:11434",
                "OLLAMA_NO_CLOUD": "1",
                "OLLAMA_NUM_PARALLEL": "1",
                "OLLAMA_MAX_LOADED_MODELS": "1",
            },
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
    except OSError as exc:
        raise RuntimeError("Could not start Ollama.") from exc
    deadline = time.monotonic() + 20
    while process.poll() is None and time.monotonic() < deadline:
        time.sleep(0.25)
        try:
            _tags()
            return
        except RuntimeError:
            pass
    if process.poll() is None:
        process.terminate()
    raise RuntimeError("Ollama did not become ready on 127.0.0.1:11434.")


def guard(name: str) -> None:
    host = inventory()
    if not host["running"]:
        raise RuntimeError("Start native Ollama first.")
    model = next((m for m in host["models"] if m["name"] == name), None)
    if model is None:
        raise ValueError("Select a downloaded local model.")
    if not model["safe"]:
        raise RuntimeError("Insufficient available memory for this model.")


def delete(name: str) -> None:
    if not _valid(name) or name not in _tags():
        raise ValueError("Select an installed local model to remove.")
    with _api("DELETE", "delete", {"model": name}, timeout=30):
        pass


def pull(name: str, *, verified_size: int | None = None) -> Iterator[dict]:
    if not _valid(name) or (verified_size is None and name not in CATALOG):
        raise ValueError("Select a model from the local catalog.")
    host = inventory()
    if not host["running"]:
        raise RuntimeError("Start native Ollama first.")
    if verified_size is not None and verified_size + GIB > host["disk_free"]:
        raise RuntimeError("Insufficient disk headroom for this download.")
    if verified_size is None and CATALOG[name] * 1.25 + 4 * GIB > host["available"]:
        raise RuntimeError("Insufficient available memory for this model.")
    with _api("POST", "pull", {"model": name, "stream": True}, timeout=120) as response:
        while line := response.readline(65537):
            try:
                if len(line) > 65536:
                    raise ValueError
                row = json.loads(line)
                status = row["status"]
                if "error" in row or not isinstance(status, str):
                    raise ValueError
                completed = row.get("completed", 0)
                total = row.get("total", 0)
                if any(type(n) is not int or n < 0 for n in (completed, total)):
                    raise ValueError
            except (ValueError, TypeError, KeyError, RecursionError) as exc:
                raise RuntimeError("Ollama failed during download.") from exc
            yield {"status": status[:120], "completed": completed, "total": total}
            if status == "success":
                return
    raise RuntimeError("Ollama download interrupted.")
