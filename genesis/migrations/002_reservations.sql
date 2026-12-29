-- Separate from the checkpoint so a crash cannot erase a dispatched request.
ALTER TABLE genesis_runs ADD COLUMN reserved_micros bigint NOT NULL DEFAULT 0
    CHECK (reserved_micros >= 0);
