"""The native CLI and manager use the same recovery and reporting boundaries."""

import json
import sys
from pathlib import Path
from unittest.mock import MagicMock
from uuid import uuid4

from genesis import __main__ as cli

from . import research


def test_resume_study_cli(monkeypatch, capsys):
    cfg = cli.Experiment.model_validate_json(
        Path("experiments/island.json").read_text()
    )
    cfg.study = "test"
    cfg.duration_hours = 1
    cfg.observer_model = cfg.model
    cfg.model_digests = {cfg.model: "pinned"}
    uid = str(uuid4())
    store = MagicMock()
    db = store.return_value.__enter__.return_value
    world = cli.island(cfg)
    db.load.return_value = (
        {"version": cli.VERSION, "experiment": cfg.model_dump()},
        world.model_dump(),
    )
    monkeypatch.setenv("DATABASE_URL", "local-test")
    monkeypatch.setattr(sys, "argv", ["genesis", "resume", uid])
    monkeypatch.setattr(cli, "Store", store)
    models = MagicMock()
    monkeypatch.setattr(cli, "LocalModels", models)
    callback = MagicMock()
    monkeypatch.setattr(research, "scheduled", callback)
    candidate = world.model_copy(update={"tick": 1})

    def fail(*_):
        return candidate, [{"outcome": "provider_error"}, {"outcome": "accepted"}]

    monkeypatch.setattr(cli, "advance", fail)
    assert cli.main() == 1
    assert json.loads(capsys.readouterr().out)["tick"] == 0
    db.commit.assert_not_called()
    callback.assert_not_called()
    models.return_value.committed.assert_not_called()
    monkeypatch.setattr(
        cli, "advance", lambda *_: (candidate, [{"outcome": "accepted"}])
    )
    assert cli.main() == 0
    assert json.loads(capsys.readouterr().out)["tick"] == 1
    db.commit.assert_called_once()
    models.return_value.committed.assert_called_once_with(1, True)
    callback.assert_called_once_with(
        uid,
        1,
        cfg.model,
        True,
        digest="pinned",
        memory_limit_gib=None,
        dsn="local-test",
    )
