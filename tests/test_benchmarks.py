from benchmarks.island import trial


def test_hourly_load_roundtrip():
    result = trial(5, 24)
    assert result["decisions"] == 120
    assert result["seconds"] > 0
    assert result["total_snapshot_bytes"] > result["peak_snapshot_bytes"] > 0
