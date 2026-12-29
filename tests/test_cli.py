import json
import os
import sys

import pytest

from genesis import __main__ as cli


@pytest.mark.skipif(not os.getenv("TEST_DATABASE_URL"), reason="PostgreSQL required")
def test_cli_roundtrip(monkeypatch, capsys):
    class Local:
        def __init__(self, *args):
            pass

        def decide(self, context, schema):
            return json.dumps(
                {
                    "action": "move",
                    "target": context["site"]["routes"][0],
                    "summary": "Explore",
                }
            ), {}

    monkeypatch.setenv("DATABASE_URL", os.environ["TEST_DATABASE_URL"])
    monkeypatch.setattr(cli, "Ollama", Local)

    def execute(*args):
        monkeypatch.setattr(sys, "argv", ["genesis", *args])
        assert cli.main() == 0
        return json.loads(capsys.readouterr().out)

    run = execute("run")["run_id"]
    assert execute("resume", run, "--hours", "4")["tick"] == 5
    result = execute("export", run)
    assert len(result["events"]) == 40
    assert all(event["outcome"] == "accepted" for event in result["events"])
    assert result["state"]["tick"] == 5
