# GENESIS

A local-first laboratory for observing how autonomous agents cooperate, compete and form societies under explicit environmental constraints. Researchers choose initial conditions and inspect evidence. No social outcome is required. Simulated needs and affect are behavioral variables and imply nothing about consciousness.

Start with [architecture and decisions](docs/architecture.md) and the [delivery backlog](docs/backlog.md). The first experiment is **001 – The Island**, twenty unrelated adults with equal supplies and shared natural resources, without formal institutions. The long-term observer pairs a navigable map and individual timelines with searchable evidence and comparative metrics.

## First slice · Headless Island runner

Python 3.12 and PostgreSQL 17 run in Docker Compose. Inference stays on the host. Use Docker Desktop and a trusted native Ollama daemon with cloud access disabled and a locally downloaded instruction model. The default is qwen2.5:3b. No external provider is configured. Local model names alone cannot verify daemon routing. On macOS keep Ollama native for Metal acceleration.

```sh
docker compose build lab
docker compose run --rm -T lab run --hours 1
docker compose run --rm -T lab resume RUN_UUID --hours 4
docker compose run --rm -T lab export RUN_UUID > run.json
```

Use the printed UUID in place of RUN_UUID. Standard output contains JSON and standard error carries progress. Interrupting discards only the unfinished hour. Resume may repeat its inference calls. A round where every request failed is recorded and stops the invocation with a nonzero exit. Check Ollama before resuming. Database data remains in the Compose volume after `docker compose down`. PostgreSQL has no published port. This setup uses development credentials on a local network. Override GENESIS_SUBNET if its subnet conflicts.

Copy [the JSON experiment](experiments/island.json) into experiments/ and supply `run --config experiments/copy.json --model NAME` to vary the trial. Change population (1–100), duration (1–8760 hours), sites, finite stocks, seed, model, decision interval, timeout per HTTP operation and run-wide proposal limit. The initial 100 decisions allow five rounds for 20 agents. Raise deliberately for longer runs. Every request has a 4096-token context setting and 192 generated token limit. At most one retry on connection or gateway failures. Decisions include rejected attempts. Set record_responses to true to retain JSON-escaped model text. Exports contain private data.

At hour 1 and each interval thereafter the engine shuffles all agents using the seed and hour. Agents act sequentially on current observations. Between rounds food and water urgency increase, capped at 100. Needs do not yet cause death. Each agent sees six recent personal experiences. Move follows a directed route. Gather transfers one local unit. Consume spends food or water. Give transfers one owned unit. Say delivers a local private message. Rest passes. Contacts count successful exchanges and conversations, without inferring friendship. Stock does not regenerate. Live models may diverge across seeded runs. JSON evidence includes configuration, latest checkpoint and ordered events. Exact replay, full cognition and the graphical simulation observer are future milestones.

## Verification

```sh
docker compose run --rm -T --entrypoint python lab -m pytest -q -p no:cacheprovider tests
```

This writes isolated test runs to the project database. CI uses disposable PostgreSQL and mocks inference. For host development create a Python 3.12 virtual environment, install requirements.txt, run `python -m pytest tests` and `ruff check`. Set TEST_DATABASE_URL for integration tests and DATABASE_URL for the host CLI. SQL migrations apply automatically. Never point tests at research data.
