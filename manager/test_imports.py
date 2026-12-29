import io
import json
from contextlib import nullcontext
from unittest.mock import Mock

import httpx
import pytest

from . import imports, native
from .registry import MUNIN


@pytest.mark.parametrize(
    "name",
    [
        "library/llama3.2:1b",
        "munin-ministral3:8B",
        "/etc/passwd",
        "../m:8b",
        "other.host/m:8b",
        "a:cloud",
        "b:8b?",
        "qwen3",
        MUNIN,
    ],
)
def test_reject_non_library_before_network(monkeypatch, name):
    request = Mock(side_effect=AssertionError)
    monkeypatch.setattr(httpx, "get", request)
    with pytest.raises(ValueError):
        imports.manifest(name)
    request.assert_not_called()


def test_manifest_requires_local_weights(monkeypatch):
    doc = {
        "layers": [{"mediaType": "application/vnd.ollama.image.model", "size": 123}],
        "config": {"size": 3},
    }

    def get(url, **kwargs):
        assert url == "https://registry.ollama.ai/v2/acme/text/manifests/v1"
        assert not kwargs["trust_env"]
        return httpx.Response(200, json=doc, request=httpx.Request("GET", url))

    monkeypatch.setattr(httpx, "get", get)
    assert imports.manifest("acme/text:v1")["size"] == 126
    doc["layers"][0]["mediaType"] = "remote"
    with pytest.raises(RuntimeError):
        imports.manifest("acme/text:v1")


@pytest.fixture
def host(monkeypatch):
    state = {
        "available": 10 * native.GIB,
        "running": True,
        "disk_free": 10 * native.GIB,
        "disk_used": native.GIB,
        "models": [{"name": "local:1", "size": native.GIB, "digest": "original"}],
    }
    monkeypatch.setattr(native, "inventory", lambda: state)
    return state


def test_preflight(host, monkeypatch):
    monkeypatch.setattr(
        imports, "manifest", lambda name: {"size": native.GIB, "digest": "other"}
    )
    with pytest.raises(ValueError, match="changed"):
        imports.preview("qwen3:8b", 3)
    with pytest.raises(ValueError, match="already"):
        imports.preview("local:1", 2)
    assert imports.preview("new:1", 2)["size"] == native.GIB
    host["available"] = native.GIB
    assert imports.preview("new:1", 2)["storage_only"]
    with pytest.raises(RuntimeError, match="limit"):
        imports.preview("new:1", 1)
    host["disk_free"] = native.GIB
    with pytest.raises(RuntimeError, match="free disk"):
        imports.preview("new:1", None)


@pytest.mark.parametrize(
    "text",
    [
        "FROM llama3.2:cloud",
        "FROM /tmp/sample.gguf",
        "FROM ../sample.gguf",
        "FROM local:1\nFROM another:2",
        "FROM local:1\nADAPTER foo",
        "FROM local:1\nPARAMETER num_ctx 1000000",
        "FROM local:1\nPARAMETER temperature nan",
    ],
)
def test_modelfile_rejections(host, text):
    with pytest.raises(ValueError):
        imports.create("custom:v1", text, None)
    with pytest.raises(ValueError):
        imports.create(MUNIN, "FROM local:1", None)


def test_imports(host, monkeypatch, tmp_path):
    monkeypatch.setattr(imports, "STAGING", tmp_path)
    data = tmp_path / "input.gguf"
    data.write_bytes(b"GGUFmock")
    (tmp_path / "alias.gguf").symlink_to(data)
    with pytest.raises(ValueError):
        imports.create("test:1", "FROM alias.gguf", None)

    def post(url, content, **kwargs):
        assert url.startswith("http://127.0.0.1:11434/api/blobs/sha256:")
        assert content.read() == b"GGUFmock"
        return httpx.Response(201, request=httpx.Request("POST", url))

    def api(method, route, payload, **kwargs):
        assert method == "POST" and route == "create"
        assert payload.get("from") == "local:1" or payload["files"][
            "input.gguf"
        ].startswith("sha256:")
        assert payload["parameters"] == {"temperature": 0.5}
        host["models"].append({"name": payload["model"], "digest": "new"})
        return nullcontext(io.BytesIO(json.dumps({"status": "success"}).encode()))

    monkeypatch.setattr(httpx, "post", post)
    monkeypatch.setattr(native, "_api", api)
    for i, source in enumerate(["input.gguf", "local:1"]):
        record = imports.create(
            f"test:{i}", f"FROM {source}\nPARAMETER temperature 0.5", 3
        )
        assert record["digest"] == "new" and record["base"] == source


def test_pressure(monkeypatch):
    monkeypatch.setattr(
        native,
        "_probe",
        lambda *args: (
            "2" if "pressure" in args[-1] else "total = 5M used = 1.50M free = 3.50M"
        ),
    )
    assert native._pressure() == {"pressure": 2, "swap_used": 1572864}
