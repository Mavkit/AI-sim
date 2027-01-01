"""Transactional, append-only simulation evidence and recovery points."""

from collections.abc import Iterator
from pathlib import Path
from types import TracebackType
from typing import Self
from uuid import UUID, uuid4

import psycopg
from psycopg.types.json import Jsonb

from .world import Experiment, StockChange, World


class StaleTickError(RuntimeError):
    """The run cannot advance from the caller's checkpoint."""


class Store:
    def __init__(self, dsn: str, *, readonly: bool = False) -> None:
        self._dsn = dsn
        self._readonly = readonly

    def __enter__(self) -> Self:
        self._db = psycopg.connect(self._dsn, autocommit=True, connect_timeout=3)
        try:
            if self._readonly:
                self._db.execute("SET default_transaction_read_only = on")
            else:
                self._migrate()
        except BaseException:
            self._db.close()
            raise
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        self._db.close()

    def _migrate(self) -> None:
        directory = Path(__file__).with_name("migrations")
        with self._db.transaction():
            # Serialize first boot when independent runners start together.
            self._db.execute(
                "SELECT pg_advisory_xact_lock(hashtext('genesis.migrations'))"
            )
            self._db.execute(
                "CREATE TABLE IF NOT EXISTS genesis_migrations (version text PRIMARY KEY)"
            )
            applied = {
                row[0]
                for row in self._db.execute("SELECT version FROM genesis_migrations")
            }
            migrations = sorted(directory.glob("*.sql"))
            if not migrations or applied.difference(path.name for path in migrations):
                raise RuntimeError("Missing or incompatible GENESIS migrations")
            for path in migrations:
                if path.name not in applied:
                    self._db.execute(path.read_text(encoding="utf-8"))
                    self._db.execute(
                        "INSERT INTO genesis_migrations (version) VALUES (%s)",
                        (path.name,),
                    )

    def transaction(self):
        """Commit a matched set of independent runs together."""
        return self._db.transaction()

    def create(self, config: dict, state: dict) -> str:
        run = uuid4()
        with self._db.transaction():
            self._db.execute(
                "INSERT INTO genesis_runs (id, config) VALUES (%s, %s)",
                (run, Jsonb(config)),
            )
            self._checkpoint(run, 0, state)
        return str(run)

    def _checkpoint(self, run: UUID, tick: int, state: dict) -> None:
        self._db.execute(
            "INSERT INTO genesis_checkpoints (run_id, tick, state) VALUES (%s, %s, %s)",
            (run, tick, Jsonb(state)),
        )

    def load(self, run_id: str, tick: int | None = None) -> tuple[dict, dict]:
        result = self._db.execute(
            """SELECT r.config, c.state FROM genesis_runs r
               JOIN genesis_checkpoints c ON c.run_id = r.id AND c.tick = COALESCE(%s::bigint, r.latest_tick)
               WHERE r.id = %s""",
            (tick, UUID(run_id)),
        ).fetchone()
        if result is None:
            raise KeyError(run_id)
        return result[0], result[1]

    def reserve(self, run_id: str, tick: int, amount: int) -> bool:
        """Autocommit the worst case before dispatch, even for concurrent runners."""
        if not 0 < amount <= 10**12 or self._db.info.transaction_status:
            raise ValueError("Invalid reservation or active transaction")
        return (
            self._db.execute(
                """
            UPDATE genesis_runs SET reserved_micros=reserved_micros+%s
            WHERE id=%s AND latest_tick=%s AND reserved_micros+%s <=
              (config->'experiment'->>'max_cost_micros')::bigint
            """,
                (amount, UUID(run_id), tick - 1, amount),
            ).rowcount
            == 1
        )

    def release_unused(self, run_id: str, unused: int) -> None:
        if unused < 0:
            raise ValueError("Invalid settlement")
        if unused:
            self._db.execute(
                "UPDATE genesis_runs SET reserved_micros=reserved_micros-%s WHERE id=%s",
                (unused, UUID(run_id)),
            )

    def commit(self, run_id: str, tick: int, state: dict, events: list[dict]) -> None:
        run = UUID(run_id)
        with self._db.transaction(), self._db.cursor() as cursor:
            # Concurrent writers must win this compare-and-set before appending.
            cursor.execute(
                "UPDATE genesis_runs SET latest_tick = %s WHERE id = %s AND latest_tick = %s",
                (tick, run, tick - 1),
            )
            if cursor.rowcount != 1:
                raise StaleTickError(f"Cannot advance run {run} to tick {tick}")
            self._checkpoint(run, tick, state)
            if events:
                cursor.executemany(
                    """INSERT INTO genesis_events (run_id, tick, ordinal, payload)
                       VALUES (%s, %s, %s, %s)""",
                    ((run, tick, i, Jsonb(event)) for i, event in enumerate(events)),
                )

    def events(
        self,
        run_id: str,
        *,
        after: int = 0,
        through: int = 2**63 - 1,
        compact: bool = False,
    ) -> Iterator[dict]:
        run = UUID(run_id)
        with self._db.transaction(), self._db.cursor(name="genesis_export") as cursor:
            if not self._db.execute(
                "SELECT 1 FROM genesis_runs WHERE id = %s", (run,)
            ).fetchone():
                raise KeyError(run_id)
            cursor.execute(
                """SELECT CASE WHEN %s THEN payload - 'observation' - 'response_json' ELSE payload END FROM genesis_events WHERE run_id = %s AND tick > %s
                   AND tick <= %s ORDER BY tick, ordinal""",
                (compact, run, after, through),
            )
            for (event,) in cursor:
                yield event

    def study_timings(self, config: Experiment, version: dict) -> list[int]:
        """Bound timing samples to recent matched local worlds. Skip copied branch prefixes."""
        from collections import Counter

        fields = (
            "study",
            "language",
            "context_limit",
            "concurrency",
            "reasoning",
            "keep_alive_seconds",
            "model_digests",
            "decision_interval",
            "population",
            "observer_model",
        )
        match = config.model_dump(include=set(fields))
        candidates = self._db.execute(
            """
            SELECT id,config->'experiment'->'assignments'
              FROM genesis_runs
             WHERE config->'experiment' @> %s AND config->'version'=%s
               AND NOT config ? 'parent' AND latest_tick>0
             ORDER BY created_at DESC LIMIT 10
        """,
            (Jsonb(match), Jsonb(version)),
        ).fetchall()
        distribution = Counter(config.assignments.values())
        samples = []
        for run, assignments in candidates:
            if not assignments or Counter(assignments.values()) != distribution:
                continue
            rows = self._db.execute(
                """
                SELECT payload->'usage'->'latency_ms'
                  FROM genesis_events WHERE run_id=%s AND payload->>'source'='model'
                 ORDER BY tick DESC,ordinal DESC LIMIT 500
            """,
                (run,),
            )
            samples.extend(ms for (ms,) in rows if type(ms) is int and ms > 0)
            if len(samples) >= 500:
                break
        return samples[:500]

    def recent(self) -> list[dict]:
        rows = self._db.execute("""
            SELECT r.id::text,r.latest_tick,
                   (r.config->'experiment'->>'name') ||
                   CASE WHEN r.latest_tick>0 AND NOT EXISTS (
                     SELECT 1 FROM genesis_events e WHERE e.run_id=r.id
                       AND e.payload->'usage' ? 'latency_ms'
                   ) THEN ' · no model timing data' ELSE '' END,
                   r.config->'version',c.state->'decisions',c.state->'tokens',
                   r.config->'experiment'->'duration_hours',r.config->'experiment'->'max_decisions',
                   r.config->'experiment'->'max_tokens',r.config->'experiment'->'study',
                   r.config->'experiment'->'context_limit',r.config->'experiment'->'population',
                   r.config->'experiment'->'deadline',c.state->'atlas'->'next_round_size',
                   c.state->'atlas'->'extinct'
            FROM genesis_runs r JOIN genesis_checkpoints c
              ON r.id=c.run_id AND r.latest_tick=c.tick
            WHERE r.config ? 'experiment' AND c.state ? 'agents'
            ORDER BY r.created_at DESC LIMIT 100""")
        return [
            dict(
                zip(
                    (
                        "id",
                        "tick",
                        "name",
                        "version",
                        "decisions",
                        "tokens",
                        "duration_hours",
                        "max_decisions",
                        "max_tokens",
                        "study",
                        "context_limit",
                        "population",
                        "deadline",
                        "next_round_size",
                        "extinct",
                    ),
                    row,
                    strict=True,
                )
            )
            for row in rows
        ]

    def elapsed(self, run_id: str, start: int, end: int) -> float:
        """Wall time between checkpoints, including pauses and branch delays."""
        row = self._db.execute(
            """SELECT EXTRACT(epoch FROM max(recorded_at)-min(recorded_at))
               FROM genesis_checkpoints WHERE run_id=%s AND tick IN (%s,%s)""",
            (UUID(run_id), start, end),
        ).fetchone()
        return float(row[0])

    def inspection(self, run_id: str, tick: int | None = None) -> dict:
        config, state = self.load(run_id, tick)
        if "experiment" not in config or "agents" not in state:
            raise KeyError(run_id)
        rows = self._db.execute(
            """SELECT payload - 'response_json' - 'observation' FROM genesis_events
            WHERE run_id=%s AND tick<=%s ORDER BY tick DESC, ordinal DESC LIMIT 500""",
            (UUID(run_id), state["tick"]),
        )
        spec = config["experiment"]
        models = {
            k: spec.get("assignments", {}).get(k, spec.get("model", "unknown"))
            for k in state["agents"]
        }
        if spec.get("geography"):
            config006 = Experiment.model_validate(spec)
            models = {k: config006.model_for(k) for k in state["agents"]}
        return {
            "state": state,
            "models": models,
            "events": list(reversed([row[0] for row in rows])),
        }

    def fork(self, run_id: str, tick: int, change: StockChange | None = None) -> str:
        """Copy a committed prefix atomically. Never overwrite historical evidence."""
        parent = UUID(run_id)
        child = uuid4()
        with self._db.transaction():
            spec, current = self.load(run_id)
            if not 0 <= tick <= current["tick"]:
                raise KeyError("Unknown checkpoint")
            if change:
                from .engine import exhausted

                checkpoint = self._db.execute(
                    "SELECT state FROM genesis_checkpoints WHERE run_id=%s AND tick=%s",
                    (parent, tick),
                ).fetchone()
                config = Experiment.model_validate(spec["experiment"])
                if not checkpoint or exhausted(
                    World.model_validate(checkpoint[0]), config
                ):
                    raise ValueError("Checkpoint already at a limit")
                data = config.model_dump()
                data["interventions"].append({**change.model_dump(), "tick": tick + 1})
                spec["experiment"] = Experiment.model_validate(data).model_dump()
            spec["parent"] = {"id": str(parent), "tick": tick}
            self._db.execute(
                "INSERT INTO genesis_runs(id,config,latest_tick) VALUES (%s,%s,%s)",
                (child, Jsonb(spec), tick),
            )
            copied = self._db.execute(
                """INSERT INTO genesis_checkpoints(run_id,tick,state,recorded_at)
                SELECT %s,tick,state,recorded_at FROM genesis_checkpoints WHERE run_id=%s AND tick<=%s""",
                (child, parent, tick),
            )
            self._db.execute(
                """
                UPDATE genesis_runs SET reserved_micros=COALESCE((SELECT (state->>'cost_micros')::bigint
                  FROM genesis_checkpoints WHERE run_id=%s AND tick=%s),0)
                WHERE id=%s""",
                (child, tick, child),
            )
            if copied.rowcount != tick + 1:
                raise RuntimeError("Incomplete checkpoint history")
            self._db.execute(
                """INSERT INTO genesis_events(run_id,tick,ordinal,payload)
                SELECT %s,tick,ordinal,payload FROM genesis_events WHERE run_id=%s AND tick<=%s""",
                (child, parent, tick),
            )
        return str(child)

    def history(
        self, run_id: str, through: int, *, compact: bool = False
    ) -> Iterator[tuple[int, dict, list[dict]]]:
        with self._db.transaction(), self._db.cursor(name="genesis_history") as cursor:
            cursor.execute(
                """SELECT c.tick,CASE WHEN %s THEN jsonb_build_object('tick', c.state->'tick') ELSE c.state END,coalesce((
                SELECT jsonb_agg(e.payload ORDER BY e.ordinal) FROM genesis_events e
                WHERE e.run_id=c.run_id AND e.tick=c.tick),'[]'::jsonb)
                FROM genesis_checkpoints c WHERE c.run_id=%s AND c.tick<=%s ORDER BY c.tick""",
                (compact, UUID(run_id), through),
            )
            yield from cursor
