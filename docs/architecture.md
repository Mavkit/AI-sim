# Architecture decisions

## ADR 001 · Accepted · One Python process per runner

Start with a headless Python 3.12 modular monolith. CLI now, FastAPI commands and read-only WebSocket projections later. React, TypeScript and PixiJS will consume those projections. Keep the observer outside cognition. The experiment owns configuration, seed and limits. The world owns locations and physical rules. The engine orders turns and alone applies transitions. The runtime sees a private projection. The gateway translates requests to providers without tools or database access. This keeps a single writer and a small operational footprint on Apple Silicon. Revisit workers after profiling.

## ADR 002 · Accepted · Proposals are untrusted data

One tick represents one virtual hour. Each scheduled actor receives its own identity, recent experiences, supplies, visible peers, local stocks and adjacent routes. It can submit a single JSON object with action, optional target and resource, and a short public summary. The engine supplies identity and time, checks schema, proximity, ownership and stock at execution, and records outcomes including rejections. No hidden reasoning, executable content or authoritative model state. Later agreements require explicit consent and versioned enforcement. Researcher interventions have separate provenance. Never expose credentials or network tools in the prompt.

## ADR 003 · Accepted · Transactional checkpoints

PostgreSQL stores immutable run configuration, ordered decision events and versioned world checkpoints. Commit each completed tick atomically with its evidence. Resume only from committed boundaries. Use a per-tick seeded schedule and stable ordering. Live inference can vary even for identical seeds. Preserve proposed actions for future recorded replay. Future branches reference a parent and checkpoint without overwriting observations. Bound in-memory agent history separately from the audit log. Add semantic indexing when retrieval tests justify it.

## ADR 004 · Accepted · Native Apple Silicon inference

Keep privileged installation, model lifecycle and hardware sampling in a separate host application. Bind to loopback. Validate host and mutating browser requests. Allow fixed operations only, with explicit UI confirmations for install, pull and delete. Never expose this interface as an agent tool. A single background operation owns the manager lock. The host reuses the same engine, configuration, event schema and PostgreSQL volume as Compose. Decisions resolve model assignments by engine-supplied actor ID. Benchmarks use isolated ephemeral worlds. If RAM cannot be estimated, block new workloads. Prefer measured task success over speed.
