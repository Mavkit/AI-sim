# GENESIS

See [006E · 200 years](docs/five-civilizations.md#006e--200-years) for an 800-hour run of the 006D rules and a matched comparison through year 42.

See [006D · Generations](docs/five-civilizations.md#006d--generations) for accelerated aging, families, inheritance and potentially lethal disputes.

See [006C · Survival and well-being](docs/five-civilizations.md#006c--survival-and-well-being) for limited renewable resources, weather, health and the Quality of Life report.

See [006B · Social development](docs/five-civilizations.md#006b--social-development) for the matched seven-day study with voluntary conversation, shared projects and social needs.

See [006 · The Five Civilizations](docs/five-civilizations.md) for shared-world setup, controls and validation limits.

A local-first laboratory for observing how autonomous agents cooperate, compete and form societies under explicit environmental constraints. Researchers choose initial conditions and inspect evidence. No social outcome is required. Simulated needs and affect are behavioral variables and imply nothing about consciousness.

Start with [architecture and decisions](docs/architecture.md) and the [delivery backlog](docs/backlog.md). The first experiment is **001 – The Island**, twenty unrelated adults with equal supplies and shared natural resources, without formal institutions. The long-term observer pairs a navigable map and individual timelines with searchable evidence and comparative metrics.

## Open the Model Manager on macOS

Double-click **GENESIS.command** in Finder. Prerequisites are Python 3.12, Node.js 22.12+ with npm, and Docker Desktop for saving runs. The launcher installs project dependencies, builds the React dashboard and opens [the local observer](http://127.0.0.1:8765). Keep its window open while using it. Control-C stops the dashboard. A separately started Ollama service can stay resident.

1. Check CPU, GPU and available memory. Choose **Install** if Ollama is missing. Confirm to install the native Homebrew formula or, without Homebrew, the signed macOS app under ~/Applications. Start an existing installation with **Start**. GENESIS launches its own daemon on loopback with cloud disabled and a single loaded model. It does not reconfigure an already running daemon. Use a trusted local-only daemon.
2. Choose a catalog entry and confirm its download. Progress is per layer. Download sizes are estimates. Deletion removes a model from the shared local Ollama library after confirmation. An unavailable assignment blocks new launches until replaced.
3. Benchmark installed models twice across ten independent Island situations with one click. Reliability measures valid proposals, acceptance measures executable actions, and quality measures goal completion. Each recommendation uses safe models with measured success and matching versions. See [benchmark interpretation, native scheduling and measurements](docs/scheduling.md).
4. Under **Model assignments**, choose an **Experiment**, a local model and **Apply model**. Each scenario saves its own default and optional agent overrides. Island supports a001 through a100. Fixed scenarios show only their own agents. Existing shared settings seed each scenario the first time you save. **New trial → Edit models** opens the selected scenario’s settings. **New trial** saves only assignments matching the selected population. Existing trials retain their original models. Applying to the entire experiment clears only that scenario’s overrides. **Run one hour** starts a fresh 20-person trial with the Island assignments. The result includes the run UUID and acceptance count. Use **Simulation trials** for longer runs and **Research tools** for exports. Manager preferences and scores stay under .genesis/. For independent CLI configs use an optional `"assignments": {"a001":"llama3.2:1b"}` alongside the default model.

The native manager runs inference on macOS. Only PostgreSQL runs in Docker on this path, with port 55432 bound to loopback. The dashboard is a local single-user administrative interface. Do not expose it via a proxy. [API schema](http://127.0.0.1:8765/docs) is available while running. The manager serializes work and checks available free and inactive memory against estimated model size × 1.25 plus 2 GiB per model, with another 2 GiB reserved for the system. This conservative preflight cannot guarantee memory availability during a run. The native CLI checks host memory for benchmarked studies. Legacy CLI runs rely on the operator for memory checks.

## First slice · Headless Island runner

Python 3.12 and PostgreSQL 17 run in Docker Compose. Inference stays on the host. Use Docker Desktop and a trusted native Ollama daemon with cloud access disabled and a locally downloaded instruction model. The default is qwen2.5:3b. No external provider is configured. Local model names alone cannot verify daemon routing. On macOS keep Ollama native for Metal acceleration.

```sh
docker compose build lab
docker compose run --rm -T lab run --hours 1
docker compose run --rm -T lab resume RUN_UUID --hours 4
docker compose run --rm -T lab export RUN_UUID > run.json
```

Use the printed UUID in place of RUN_UUID. Standard output contains JSON and standard error carries progress. Interrupting discards only the unfinished hour. Resume may repeat its inference calls. A round where every request failed is recorded and stops the invocation with a nonzero exit. Check Ollama before resuming. Database data remains in the Compose volume after `docker compose down`. The base Compose file publishes no database port. Keep the native override active with COMPOSE_FILE=compose.yaml:compose.native.yaml when mixing dashboard and CLI sessions to avoid recreating the database container. This setup uses development credentials on a local network. Override GENESIS_SUBNET if its subnet conflicts.

Copy [the JSON experiment](experiments/island.json) into experiments/ and supply `run --config experiments/copy.json --model NAME` to vary the trial. Change population (1–100), duration (1–8760 hours), sites, finite stocks, seed, model, decision interval, timeout per HTTP operation and run-wide proposal limit. The initial 100 decisions allow five rounds for 20 agents. Raise deliberately for longer runs. Each native Ollama request has a 4096-token context setting and 192 generated token limit. At most one retry on connection or gateway failures. Decisions include rejected attempts. Set record_responses to true to retain JSON-escaped model text. Exports contain private data.

At hour 1 and each interval thereafter the engine shuffles all agents using the seed and hour. Agents act sequentially on current observations. Between rounds food and water urgency increase, capped at 100. Needs do not yet cause death. Each agent stores six recent experiences plus ranked private memories. Move follows a directed route. Gather transfers one local unit. Consume spends food or water. Give transfers one owned unit. Say delivers a local private message. Rest passes. Contacts count successful exchanges and conversations. Directional judgments can produce observer-only relationship indicators. Stock does not regenerate. Live models may diverge across seeded runs. JSON evidence includes configuration, latest checkpoint and ordered events. Replay checks saved decisions against every committed checkpoint.

## Agent cognition

Use the [memory design](docs/memory.md) and [social protocol](docs/social.md) to interpret observations. Optional JSON keys include the following settings.

```json
{
  "profiles": {
    "a001": {"goal":"Explore the coast","traits":{"trust":0.35},"values":["independence"]}
  },
  "reflection_interval": 4,
  "recall_limit": 4,
  "react_to_messages": true,
  "max_tokens": 50000
}
```

Profiles override seeded traits, values, goals, ambitions and background. Reflection runs every N personal turns. The model can propose plans, a revised goal at reflection time, or one repeated gathering turn. The engine checks stock again. A successful interaction can schedule an earlier decision, so max_decisions may be reached sooner than the baseline estimate. The optional token budget reserves one 4096-token window before each decision and charges reported input plus output, or the full window for missing telemetry. This is local accounting, not a hardware limit. Cached actions charge zero. Agent statements, plans and summaries are fallible. Derive findings about transfers and movements from accepted actions and checkpoints.

## Observer controls

Open **New trial** to set a seed, population, schedule and limits. Creation freezes the saved model assignments. Use **Step one hour** or **Start trial**. Only one dashboard job runs at a time. Pause waits for the current hour to commit. If the dashboard process stops, restart it and select the last saved run. The worker runs as fast as inference allows up to its limits. Keep the Mac awake.

**Inspect runs** reads the latest checkpoints of the 100 newest trials, including earlier engine versions. Select the matching run ID independently of the control panel. The zoomable site diagram shows connections, occupants and resources. Distances are illustrative. Select an agent for its private records. Conversation search covers delivered messages among the latest 500 run events. Use CLI export for complete history. WebSocket updates sample committed hours once a second and may skip intermediate views. Refresh manually if disconnected. Older tests may appear with “no model timing data” in their titles. Treat them as unverified.

For **006 · The Five Civilizations**, open **Inspect runs**, choose the experiment run and select **Watch world**. Click an island title to zoom, select a resident or boat to inspect the agent, or use **All islands** to zoom out. Shirt and sail colors show origin. The global view includes private delivered messages. The simulation resolves decisions in batches. The viewer animates each saved batch and illustrates sea positions from recorded voyages and simulated hours. **Pause viewer** leaves the experiment running. **Replay** uses the latest 500 events at the selected checkpoint. **Latest** catches up to that checkpoint. Use **Follow latest** to resume automatic checkpoint updates and **Return to research map** for overlays and geographic filters.

**Island Reports** sits beside the world viewer toggle for Experiment 006. Open it without pausing the world. Choose **Worldwide** or an island. Population and reserves describe the selected checkpoint. Events are counted at the site where they occurred, including visits. A person at sea counts in the worldwide population only. Group letters on messages refer to founding civilizations. **Conversations** includes delivered speech only. Two-way pairs have at least one message in each direction within the displayed scope and period. **Society** shows current ties, technology and leadership. **Daily reports** summarizes simulated 24-hour periods directly from recorded actions. The last day may be partial. **Timeline** includes a separate filter for unsuccessful attempts. Select an event or day to inspect its checkpoint and use **Follow latest** to return to live updates. Older events are read from saved checkpoints. If a single hour fills the entire 500-event inspection window the report flags the limit instead of showing incomplete counts.

For the four-site Island, choose **Inspect runs → Experiment run → Watch island**. The default site map stays available with **Return to site map**. While following the latest checkpoint, the manager previews accepted turns as they finish. Unsaved turns can disappear if an hour is discarded. Movement between sites is illustrated. Speech bubbles show delivered messages, including private conversations. Select a character to inspect their saved profile. Stocks and profiles reflect the saved hour. **Replay** animates accepted actions in the most recent 500 events up to the selected checkpoint. **Latest** skips the animation queue. Playback speed and pause affect only the viewer. Older managers and external runners show checkpoint updates only.

Launch with `GENESIS_READ_ONLY=1 .venv/bin/python -m manager` after building to reject all dashboard mutations, including model operations. This setting protects the dashboard only. Independent CLI processes can still advance trials. Read-only queries use PostgreSQL read-only sessions. No other users should have access to this local research interface.

## Verification

```sh
docker compose run --rm -T --entrypoint python lab -m pytest -q -p no:cacheprovider tests
```

Each test session creates and removes a dedicated PostgreSQL schema. The test user needs schema creation privileges. CI uses disposable PostgreSQL and mocks inference. For host development create a Python 3.12 virtual environment, install requirements.txt, run `python -m pytest tests` and `ruff check`. Set TEST_DATABASE_URL for integration tests and DATABASE_URL for the host CLI. SQL migrations apply automatically. Never point tests at research data.

## Optional collective property

Enable **Allow voluntary shared storehouses** in a new trial or set `"storehouses": true` in its JSON. The control condition leaves the option disabled. Eligible agents may propose, jointly construct, use or leave a storehouse. [Charter terms](docs/commons.md) specify voluntary entry, withdrawal privileges and material recovery. The fixed charter is one experimental mechanism. Neither proposals nor completed buildings are guaranteed.

## Replay, restore and compare

Expand **Inspect runs** and the research tools. Compare the selected run with another run or download [JSON, CSV and Markdown evidence](docs/reports.md). Browser reports and comparisons support up to 50,000 decisions per run to bound server memory. Use the streaming JSON CLI export for larger runs.

Every hour is a snapshot. Fork a selected hour to restore it into an independent paused trial, including the configuration, original decision budget usage, prior events and parent reference. This physically copies the prefix, so storage scales with the selected hour. The parent stays unchanged. A fork of a completed hour at the limit cannot advance further. Create a fresh trial with another model to compare independent treatments.

```sh
docker compose run --rm -T lab replay RUN_UUID
docker compose run --rm -T lab fork RUN_UUID --tick 1
```

Replay is offline. The verifier rebuilds the initial world and re-executes recorded decisions in order, including invalid actions, provider errors and cached plans. It checks every event and checkpoint. With record_responses enabled it re-parses the original returned text. Otherwise it uses saved proposals and reproduces malformed outcomes with invalid input. This verifies engine consistency, not model repeatability.

## Performance

See [measured Island workloads](benchmarks/README.md) for the 5, 20, 50 and 100 agent runs, a 365-virtual-day recovery check and separate native inference observations.

## Controlled shortages and replenishment

In **Inspect runs → Research tools**, choose the checkpoint immediately before the treatment. Enable **Change resources in branch** and choose a site, good and absolute quantity. Fork the run, select its new ID under Simulation trials and advance one hour. A zero resets that site's stock of the chosen good to zero. The engine applies the change before that hour's actions. Agents learn through their local observations. Other sites and personal supplies are untouched. The original run remains available as a control.

For scheduled changes include `"interventions": [{"tick": 12, "location": "spring", "resource": "water", "quantity": 0}]` in the experiment JSON. At most 100 scheduled changes are allowed per run, one per hour. The engine records before and after quantities with researcher provenance. They do not count toward agent decisions. Forks inherit existing schedules.

## Voluntary governance

Set `"institutions": true` in an Island configuration to permit local councils, enterprises and clubs. This only makes the actions available. The initial world has no memberships, treasury, levy or office. The charter proposer chooses majority or unanimity. A second adult must join before a charter takes effect. Votes authorize amendments, resource levies, grants, election and recall. Automatic collections affect only participating members at that site. Treasury balances are separate from personal inventory. Use matching control trials with the flag off.

In **New trial**, choose **Allow organizations and contracts**. Inspect the **Institutions** tab for local membership, public funds, votes, open orders, and changes involving the selected agent. The [charter protocol](docs/governance.md) and [market protocol](docs/market.md) describe permissions and deadlines. Eligible adults may post escrow-backed sales, hire another agent to harvest supplies, or offer a secured loan. Orders last 24 hours. A borrower has 48 hours to return the principal at the original site before forfeiting the collateral.

The [trading post configuration](experiments/commons-study.json) puts six adults with distinct starting goals at the same site. It is a targeted experimental condition. It does not prescribe actions. Use a copy with institutions disabled for a control.

Elected enterprise leaders can [hire workers and sell from the treasury](docs/enterprise.md). Only unreserved assets can be committed. Jobs and sales are single-unit transactions, and any unused escrow returns to the organization after 24 virtual hours.

[Daily and weekly reports](docs/periods.md) compare complete intervals using committed events and no additional inference.

[Scenario guide](docs/templates.md) covers five additional worlds, controlled comparisons and the optional action menu.

[Optional headless adapters](docs/providers.md) support structured OpenAI-compatible and Anthropic requests under explicit operator configuration. External use requires separate approval, credentials, a spending limit and an invocation flag. The dashboard stays on native Ollama.

## International Island studies

Open **New trial → International studies** for the five matched designs and a five-agent smoke test. Use **Save study models** to remember model rows, group sizes and the observer independently for each research design. The shared world preserves island order and repeated models. Check the [model prerequisites](docs/models.md) and [study runbook](docs/international.md) first. The manager previews assignments and a measured runtime estimate before creating paused runs. Select **Inspect runs → Compare model groups** for [period measurements and local commentary](docs/comparison.md). See [scheduling and benchmark results](docs/scheduling.md) for memory safeguards and current validation limits.
