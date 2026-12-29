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
