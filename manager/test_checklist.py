from . import native, studies


def test_checklist_uses_study_policy_and_cold_memory():
    name = "llama3.2:1b"
    digest = studies.REGISTRY[name]["version"]
    row = {"name": name, "digest": digest, "size": native.GIB}
    minimum = native.session_memory(row["size"]) + 2 * native.GIB
    host = {
        "running": True,
        "models": [row],
        "available": minimum,
        "pressure": 1,
        "swap_used": 0,
    }
    stats = {"digest": digest, "accepted": 1, "latency_ms": 20, "trials": 2}
    data = {"benchmarks": {name: stats}}

    def checks():
        return {r["name"]: r for r in studies.checklist(host, data)}

    result = checks()
    assert len(result) == 5
    assert result[name] == {
        "name": name,
        "problem": None,
        "required": minimum,
        "fits": True,
    }
    assert result[studies.MUNIN]["required"] is None
    assert "provenance" in result[studies.MUNIN]["problem"]
    assert result["gpt-oss:20b"]["fits"] is False
    assert "missing" in result["gpt-oss:20b"]["problem"]
    host["available"] -= 1
    assert checks()[name]["fits"] is False
    host["swap_used"] = None
    assert checks()[name]["fits"] is None
    stats["digest"] = "old"
    assert "benchmark" in checks()[name]["problem"]
    row["digest"] = "other"
    assert "differs" in checks()[name]["problem"]
    host["running"] = False
    assert all("Ollama" in r["problem"] for r in checks().values())


def test_variant_checklists_are_independent():
    host = {"running": True, "models": []}
    data = {"benchmarks": {}}
    for template, name in (("002B", studies.GRANITE), ("002C", studies.GEMMA)):
        digest = studies.REGISTRY[name]["version"]
        row = {"name": name, "digest": "changed"}
        host["models"].append(row)

        def summary(template=template):
            return {
                r["name"]: r["problem"]
                for r in studies.checklist(host, data, template=template)
            }

        assert set(summary()) == {*studies.SHARED_MODELS, name}
        assert "differs" in summary()[name]
        row["digest"] = digest
        assert "benchmark" in summary()[name]
        data["benchmarks"][name] = {
            "digest": digest,
            "accepted": 1,
            "trials": 2,
            "latency_ms": 100,
        }
        assert summary()[name] is None
        assert name not in {r["name"] for r in studies.checklist(host, data)}
