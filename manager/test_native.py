import io
import json
import subprocess
from pathlib import Path
from unittest.mock import Mock

import pytest

from manager import native

MODEL = "qwen2.5:3b"
TAGS = json.dumps(
    {
        "models": [
            {"name": MODEL, "size": 2 * native.GIB},
            {"name": "remote:cloud", "size": 400},
            {"name": "remote:latest", "remote_host": "example", "size": 400},
            {"name": "too-big:latest", "size": 32 * native.GIB},
        ]
    }
).encode()


@pytest.fixture(autouse=True)
def host(monkeypatch):
    native._hardware.cache_clear()
    monkeypatch.setattr(native.platform, "system", lambda: "Darwin")
    monkeypatch.setattr(native.platform, "mac_ver", lambda: ("15.1",))

    def probe(exe, *_args):
        if exe.endswith("system_profiler"):
            return json.dumps(
                {
                    "SPHardwareDataType": [
                        {"chip_type": "Apple M3", "physical_memory": "32 GB"}
                    ],
                    "SPDisplaysDataType": [{"sppci_model": "Apple M3"}],
                }
            )
        if exe.endswith("vm_stat"):
            return "page size of 16384\nPages free: 262144.\nPages inactive: 786432."
        return ""

    monkeypatch.setattr(native, "_probe", probe)
    monkeypatch.setattr(native, "_binary", lambda _name: None)
    monkeypatch.setattr(native.subprocess, "run", Mock(side_effect=AssertionError))
    monkeypatch.setattr(native.subprocess, "Popen", Mock(side_effect=AssertionError))
    requests = []
    replies = []

    class Connection:
        def __init__(self, address, port, timeout):
            assert (address, port) == ("127.0.0.1", 11434)
            assert timeout > 0

        def request(self, method, path, body, headers):
            requests.append((method, path, json.loads(body) if body else None))

        def getresponse(self):
            if not replies:
                raise ConnectionRefusedError
            response = io.BytesIO(replies.pop(0))
            response.status = 200
            return response

        def close(self):
            pass

    monkeypatch.setattr(native, "HTTPConnection", Connection)
    yield replies, requests
    native._hardware.cache_clear()


def test_offline_inventory(host):
    info = native.inventory()
    assert info["os"] == "macOS 15.1"
    assert info["cpu"] == info["gpu"] == "Apple M3"
    assert info["apple_silicon"]
    assert info["ram"] == 32 * native.GIB and info["available"] == 16 * native.GIB
    assert not info["running"] and not info["installed"]
    assert host[1] == [("GET", "/api/tags", None)]


def test_model_checks(host, monkeypatch):
    host[0].extend([TAGS] * 5)
    info = native.inventory()
    assert info["running"] and info["installed"]
    assert [m["name"] for m in info["models"]] == [MODEL, "too-big:latest"]
    native.guard(MODEL)
    with pytest.raises(RuntimeError):
        native.guard("too-big:latest")
    with pytest.raises(ValueError):
        native.guard("remote:cloud")
    monkeypatch.setattr(native, "_available", lambda: 0)
    with pytest.raises(RuntimeError):
        list(native.pull(MODEL))
    assert all(request[0] == "GET" for request in host[1])


def test_explicit_model_operations(host):
    replies, requests = host
    replies.extend(
        [
            TAGS,
            b'{"status":"pulling","completed":1,"total":3}\n{"status":"success"}',
            TAGS,
            b"",
        ]
    )
    assert list(native.pull(MODEL)) == [
        {"status": "pulling", "completed": 1, "total": 3},
        {"status": "success", "completed": 0, "total": 0},
    ]
    native.delete(MODEL)
    assert requests[1] == ("POST", "/api/pull", {"model": MODEL, "stream": True})
    assert requests[-1] == ("DELETE", "/api/delete", {"model": MODEL})


@pytest.mark.parametrize(
    "stream", [b"", b'{"error":"failed"}', b"{", b'{"status":"busy"}']
)
def test_failed_stream(host, stream):
    host[0].extend([TAGS, stream])
    with pytest.raises(RuntimeError):
        list(native.pull(MODEL))


def test_no_arbitrary_models(host):
    with pytest.raises(ValueError):
        list(native.pull("unlisted"))
    with pytest.raises(ValueError):
        native.delete("../oops")
    assert host[1] == []


def test_brew_install(monkeypatch):
    monkeypatch.setattr(
        native,
        "_binary",
        Mock(side_effect=[None, "/opt/homebrew/bin/brew", "/opt/homebrew/bin/ollama"]),
    )
    run = Mock()
    monkeypatch.setattr(native.subprocess, "run", run)
    native.install()
    assert run.call_args.args[0] == ["/opt/homebrew/bin/brew", "install", "ollama"]


@pytest.mark.parametrize("reject", [True, False])
def test_app_verification(tmp_path, monkeypatch, reject):
    bundle = tmp_path / "Ollama.app"
    monkeypatch.setattr(native, "USER_APP", bundle)
    commands = []

    def run(command, **kwargs):
        commands.append(command[0])
        assert kwargs["check"]
        if command[0].endswith("ditto"):
            binary = Path(command[-1]) / "Ollama.app" / native.APP_CLI
            binary.parent.mkdir(parents=True)
            binary.touch(mode=0o700)
        if command[0].endswith("codesign") and reject:
            raise subprocess.CalledProcessError(1, command)

    monkeypatch.setattr(native.subprocess, "run", run)
    if reject:
        with pytest.raises(RuntimeError):
            native.install()
        assert not bundle.exists()
    else:
        native.install()
        assert commands[-2:] == ["/usr/bin/codesign", "/usr/sbin/spctl"]
        assert (bundle / native.APP_CLI).exists()


def test_local_start(monkeypatch):
    monkeypatch.setattr(native, "_binary", lambda _: "/opt/homebrew/bin/ollama")
    monkeypatch.setattr(native, "_tags", Mock(side_effect=[RuntimeError(), {}]))
    monkeypatch.setattr(native.time, "sleep", lambda _: None)
    launch = Mock()
    launch.return_value.poll.return_value = None
    monkeypatch.setattr(native.subprocess, "Popen", launch)
    native.start()
    env = launch.call_args.kwargs["env"]
    assert env["OLLAMA_HOST"] == "127.0.0.1:11434" and env["OLLAMA_NO_CLOUD"] == "1"
    assert launch.call_args.args[0] == ["/opt/homebrew/bin/ollama", "serve"]
