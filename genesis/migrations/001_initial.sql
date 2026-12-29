CREATE TABLE genesis_runs (
    id uuid PRIMARY KEY,
    created_at timestamptz NOT NULL DEFAULT now(),
    config jsonb NOT NULL,
    latest_tick bigint NOT NULL DEFAULT 0 CHECK (latest_tick >= 0)
);

CREATE TABLE genesis_checkpoints (
    run_id uuid NOT NULL REFERENCES genesis_runs(id),
    tick bigint NOT NULL CHECK (tick >= 0),
    state jsonb NOT NULL,
    recorded_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (run_id, tick)
);

CREATE TABLE genesis_events (
    run_id uuid NOT NULL,
    tick bigint NOT NULL,
    ordinal integer NOT NULL CHECK (ordinal >= 0),
    payload jsonb NOT NULL,
    PRIMARY KEY (run_id, tick, ordinal),
    FOREIGN KEY (run_id, tick) REFERENCES genesis_checkpoints(run_id, tick)
);
