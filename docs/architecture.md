# Architecture decisions

## ADR 001 · Accepted · One Python process per runner

Start with a headless Python 3.12 modular monolith. CLI now, FastAPI commands and read-only WebSocket projections later. React, TypeScript and PixiJS will consume those projections. Keep the observer outside cognition. The experiment owns configuration, seed and limits. The world owns locations and physical rules. The engine orders turns and alone applies transitions. The runtime sees a private projection. The gateway translates requests to providers without tools or database access. This keeps a single writer and a small operational footprint on Apple Silicon. Revisit workers after profiling.

## ADR 002 · Accepted · Proposals are untrusted data

One tick represents one virtual hour. Each scheduled actor receives its own identity, recent experiences, supplies, visible peers, local stocks and adjacent routes. It can submit a single JSON object with action, optional target and resource, and a short public summary. The engine supplies identity and time, checks schema, proximity, ownership and stock at execution, and records outcomes including rejections. No hidden reasoning, executable content or authoritative model state. Later agreements require explicit consent and versioned enforcement. Researcher interventions have separate provenance. Never expose credentials or network tools in the prompt.

## ADR 003 · Accepted · Transactional checkpoints

PostgreSQL stores immutable run configuration, ordered decision events and versioned world checkpoints. Commit each completed tick atomically with its evidence. Resume only from committed boundaries. Use a per-tick seeded schedule and stable ordering. Live inference can vary even for identical seeds. Preserve proposed actions for future recorded replay. Future branches reference a parent and checkpoint without overwriting observations. Bound in-memory agent history separately from the audit log. Add semantic indexing when retrieval tests justify it.

## ADR 004 · Accepted · Native Apple Silicon inference

Keep privileged installation, model lifecycle and hardware sampling in a separate host application. Bind to loopback. Validate host and mutating browser requests. Allow fixed operations only, with explicit UI confirmations for install, pull and delete. Never expose this interface as an agent tool. A single background operation owns the manager lock. The host reuses the same engine, configuration, event schema and PostgreSQL volume as Compose. Decisions resolve model assignments by engine-supplied actor ID. Benchmarks use isolated ephemeral worlds. If RAM cannot be estimated, block new workloads. Prefer measured task success over speed.

## ADR 005 · Accepted · Cognition at the decision boundary

Version 2 checkpoints persist [private, ranked memory](memory.md), plans, individual social appraisals and [barter offers](social.md). A rotating group of up to 12 local peers bounds prompts. Agents choose actions from a context-specific JSON schema. Validate again at settlement. Keep observer-only reciprocal labels and model telemetry out of prompts. A message or exchange can wake a recipient on the following hour if it has not already had a turn. Snapshot the schedule before acting so notifications cannot recurse. Incoming interactions, urgent needs and reflection cancel cached gathering.

Use the same model call for periodic reflection to keep cost bounded. Request a short lesson and allow goal revision. Treat the result as a private interpretation, never a verified fact. Accept changes only with a successful action. Cap reflections at six. Each rejected attempt adds 15 simulated frustration points and each success removes five within 0–100, influencing episode salience. No implications about subjective experience.

Version 1 runs remain exportable. Resume requires matching prompt, options and engine. To continue a historical experiment under its original rules use its originating revision.

## ADR 006 · Matched local studies

Use the existing experiment JSON, checkpoint transaction, event schema and replay engine. The study identifier versions the cohort protocol separately from legacy Island behavior. Use the same immutable settings for all model groups. Store manifest digests and preflight benchmark evidence with the run. Keep model metadata and the hypothesis outside world perception.

Prepare each adult's observation before settling the round. The local adapter groups requests and returns responses in the original actor order. Apply actions through the normal engine in the seeded permutation, checking physical conditions again after each settlement. A provider failure leaves the whole round uncommitted. A model's invalid action is a recorded outcome. This distinction avoids giving faster groups extra turns during retries. Reserve enough tokens for a full round before starting. Retain the existing sequential path for ordinary trials.

A local journal stores pending replies, separate from committed research history. Each study arm is an independent run in PostgreSQL. Create the set atomically and retain manual control over which arm runs next. The optional observer consumes committed aggregate measurements after inference releases the study model. Its output is a separate local artifact with no transition into agent memory.
