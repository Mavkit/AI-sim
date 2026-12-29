# Delivery backlog

Work in order within each milestone. Each phase depends on the preceding phase. Each row defines an acceptance gate, not a claim of delivery.

| Phase | Prioritized work | Gate |
|---|---|---|
|0 Design|Architecture, action contract, persistence, tracking|Decisions and dependent milestones published|
|1 Foundation|Island CLI, validation, Ollama, PostgreSQL, recovery, CI|20 actors can run bounded hours, invalid proposals cannot change stock, interrupted runs resume at committed ticks and export evidence|
|2 Cognition|Individual goals, perception, memory ranking and reflection, communication, exchange, planning and budgets|Two agents can meet, remember a conversation and exchange goods without leaking private history or duplicating assets|
|3 Observer|FastAPI, WebSockets, React map, timeline, conversation search, protected controls|Playwright can create, start, pause, inspect and search a run. Observer mode denies writes server-side|
|4 Civilization|Production, ownership, contracts, social graph, voluntary institutions|Tests show conservation and consent, proposal, adoption and enforcement as distinct events. No compulsory institutions|
|5 Research|Interventions, replay, branching, analytics, provider comparisons, independent reports|Replay matches checkpoints. Restore and fork preserve parent. JSON, CSV and Markdown exports trace findings to evidence|
|6 Expansion|Profile and optimize, additional worlds, stability|Publish measured 5/20/50/100-agent results and recovery soak tests. Validate Smallville, Mars Colony, Autonomous Corporation, Two Tribes and Model Civilization Challenge configs|

MVP release requires a Compose acceptance run spanning configuration, 20 local-model agents, pause/resume, movement, conversations, exchange, private inspection, environmental intervention, snapshot restoration, unattended limits, export and repeat with a second model. Verify provider budgets and isolation before enabling any external inference.

## Current delivery status

- Phases 0–3 passed their initial milestone gates. The map displays travel connectivity. Actor search covers recent events. Broader social cognition and full-history searches remain extensions.
- Phase 4 passed the initial gate with optional storehouses, voluntary organizations, voting, treasury rules, collateral loans, sales and paid harvesting. Enterprise orders draw on escrowed treasury assets.
- Phase 5 passes the initial evidence gate with branching, replay, comparative metrics, daily and weekly digests on demand, exports and controlled stock or route changes. Optional adapters have mocked transport and budget tests. Live external compatibility remains unverified.
- Phase 6 passed its initial gate with [profile and recovery measurements](../benchmarks/README.md) and five tested scenario templates. The 30-day PostgreSQL test used synthetic agents. Live multi-model trials and unattended real-time endurance tests remain open. Track the international study separately in [#22](https://github.com/Mavkit/AI-sim/issues/22).

## International studies · Experiment 002

Gap analysis at aa0ef89, extending [civilization](https://github.com/Mavkit/AI-sim/issues/5), [research](https://github.com/Mavkit/AI-sim/issues/6) and [expansion](https://github.com/Mavkit/AI-sim/issues/7). See [issue #22](https://github.com/Mavkit/AI-sim/issues/22) for staged rollout.

Already implemented for reuse are the single-writer Island engine, seeded adult identities and private memory, engine validation, consent-based exchange, optional charters, PostgreSQL tick transactions, checkpoint forks, interventions, replay, exports, local-only Ollama routing, WebSocket observation, step/pause/resume and read-only mode. Preserve the existing trial path.

|Priority|Area|Starting coverage and acceptance gate|
|---|---|---|
|1|Registry|Partial. Expand three catalog entries with provenance, lineage, measured and unavailable fields.|
|2|European models|Missing. Verify exact Mistral and Danish weights, license and formats. Block substitutions.|
|3|Installation|Partial. Keep approved pulls, progress and deletion. Add custom imports, storage controls and measured recommendations.|
|4|Scheduling|Partial. Replace combined-residency requirement for studies. Recover pending answers, group calls against one snapshot, resolve by seeded order.|
|5|Assignments|Partial. Reuse individual overrides. Seed group allocation independently and support crossover.|
|6|Benchmarking|Partial. Repeat Island probes, record timing and validity, require measured results for selected versions.|
|7|Study configuration|Missing. Offer 001–005, equal initial access, common language, runtime estimate and deadline. Keep frontier designs inactive.|
|8|Comparison dashboard|Partial. Extend inspector with historical and normalized cohort measures, network and map modes.|
|9|Research observer|Partial. Extend descriptive reports with isolated, evidence-linked local analysis.|
|10|Comparison and export|Partial. Retain raw evidence and add model-level exports with measurement limits.|
|11|Validation|Partial. Test isolation, recovery, conflicts, UI and staged local rollout before long trials.|
|12|Documentation|Partial. Record architecture decisions, reproducibility controls, actual measurements and unresolved gates.|

[Local validation](munin.md) covers four qualified models and a replayed four-agent day. GPT-OSS remains installed pending memory headroom and individual validation. Keep the five-model rollout open under #22.

## 006 · [The Five Civilizations](https://github.com/Mavkit/AI-sim/issues/32)

004 runs separate Island copies. Keep the existing study compiler, grouped scheduler,
local qualification, private memories, agreements, markets, charter votes, JSONB
checkpoints, recorded replay, forks and observer. No schema conversion needed.

1. Compile one seeded, matched archipelago with independent model placement and private observations.
2. Validate optional research, production, travel, contact and local transfer in engine turns.
3. Add bounded generations, disputes and negotiated outcomes using existing social rules.
4. Expose presets, time controls, geographic inspection and evidence per origin even for repeated models.
5. Verify isolation, costs, replay and hardware gates before extended trials.
