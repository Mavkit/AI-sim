"""Exercise PostgreSQL restart, replay and streaming under mock social load."""

import json
import os
from pathlib import Path
from time import perf_counter

import pytest

from benchmarks.island import SocialLoad
from genesis.__main__ import VERSION
from genesis.engine import advance
from genesis.periods import generate
from genesis.replay import verify
from genesis.store import Store
from genesis.world import Experiment, World, island


@pytest.mark.skipif(not os.getenv("TEST_DATABASE_URL"), reason="PostgreSQL required")
def test_recovery_soak():
    dsn = os.environ["TEST_DATABASE_URL"]
    days = int(os.getenv("GENESIS_SOAK_DAYS", "1"))
    assert 1 <= days <= 365
    hours = 24 * days
    config = Experiment.model_validate(
        {
            **json.loads(Path("experiments/island.json").read_text()),
            "duration_hours": hours,
            "max_decisions": hours * 20,
            "decision_interval": 1,
            "institutions": True,
            "storehouses": True,
        }
    )
    initial = island(config)
    with Store(dsn) as db:
        run = db.create(
            {"version": VERSION, "experiment": config.model_dump()},
            initial.model_dump(),
        )
    model = SocialLoad()
    started = perf_counter()
    last = initial
    for day in range(days):
        with Store(dsn) as db:
            spec, saved = db.load(run)
            config = Experiment.model_validate(spec["experiment"])
            world = World.model_validate(saved)
            assert world == last and world.tick == day * 24
            for _ in range(24):
                world, events = advance(world, config, model)
                assert len(events) == 20 and all(
                    e["outcome"] == "accepted" for e in events
                )
                db.commit(run, world.tick, world.model_dump(), events)
            last = world
            # Lose the next transition before committing, then recompute from disk.
            if world.tick < hours:
                advance(world, config, model)
    committed = perf_counter()
    with Store(dsn, readonly=True) as db:
        verified = verify(db, run, VERSION)
        assert verified["verified_checkpoints"] == hours + 1
        assert verified["decisions"] == hours * 20
        replayed = perf_counter()
        assert sum(1 for _ in generate(db, run, 1)) == days
        assert sum(1 for _ in generate(db, run, 7)) == days // 7
        assert World.model_validate(db.load(run)[1]) == last
    print(
        json.dumps(
            {
                "days": days,
                "population": 20,
                "decisions": verified["decisions"],
                "checkpoints": hours + 1,
                "discarded_hours": days - 1,
                "write_seconds": committed - started,
                "replay_seconds": replayed - committed,
                "digest_seconds": perf_counter() - replayed,
            }
        )
    )
