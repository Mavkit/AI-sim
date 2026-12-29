"""Run against a disposable PostgreSQL database."""

import os
from uuid import uuid4

import pytest

from genesis.store import StaleTickError, Store


@pytest.fixture
def dsn() -> str:
    if not (url := os.getenv("TEST_DATABASE_URL")):
        pytest.skip("Set TEST_DATABASE_URL for PostgreSQL integration tests")
    return url


def test_resume_and_isolation(dsn: str) -> None:
    config = {"seed": 13}
    initial = {"tick": 0}
    evidence = [{"name": "Zoë"}, {"name": "Sam"}, {"nested": [1, 2]}]
    with Store(dsn) as db:
        run = db.create(config, initial)
        control = db.create(config, initial)
        db.commit(run, 1, {"tick": 1}, evidence[:2])
    with Store(dsn) as db:
        assert db.load(run) == (config, {"tick": 1})
        db.commit(run, 2, {"tick": 2}, evidence[2:])
        assert list(db.events(run)) == evidence
        assert db.load(control) == (config, initial)
        assert not list(db.events(control))
        with pytest.raises(KeyError):
            db.load(str(uuid4()))


def test_rollback_and_stale_writers(dsn: str) -> None:
    with Store(dsn) as db, Store(dsn) as other:
        run = db.create({}, {"tick": 0})
        with pytest.raises(TypeError):
            db.commit(run, 1, {"tick": 1}, [{"valid": True}, {"bad": object()}])
        assert other.load(run) == ({}, {"tick": 0})
        assert list(other.events(run)) == []
        db.commit(run, 1, {"tick": 1}, [{"committed": True}])
        for tick in (0, 1, 3):
            with pytest.raises(StaleTickError):
                other.commit(run, tick, {}, [])
        assert other.load(run) == ({}, {"tick": 1})
        assert list(other.events(run)) == [{"committed": True}]
