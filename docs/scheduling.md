# Native study scheduling and benchmark interpretation

## Decision order and recovery

Only the engine chooses who acts and resolves contention. Study rounds use private observations frozen before settlement. Inference groups requests by model, starting with a resident group when possible. Each request supplies its own prompt and observation with no conversation handle. Replies go back to the original seeded order. Wall-clock speed and thread completion order cannot grant extra turns.

Create a study in the native manager so every selected local model passes the benchmark gate. To continue headlessly use the native Python environment with the same PostgreSQL database and project directory, then run `python -m genesis resume RUN_UUID --hours 24`. Use one runner per study. The study adapter checks the installed and resident digests, contacts Ollama only on IPv4 loopback and ignores endpoint overrides. Ordinary Island runs retain their earlier provider and checkpoint behavior.

The manager and native CLI keep successful replies from each completed batch of concurrent requests under `.genesis/pending` until PostgreSQL commits the hour. The private local file can contain agent messages and is written with owner-only permissions. Keep it out of shared folders. A restart can reuse replies only for the same run, configuration, prompt version, private observations and action schemas. A failed request blocks the entire hour. Resume retries missing replies and records previous failed request attempts in the successful decision telemetry. Requests in flight at interruption may repeat. PostgreSQL remains authoritative. A pending file cannot advance the world independently.

When an observer is configured, both the native CLI and the manager release the last study model before daily or final analysis. The observer uses a separate 4,096-token context and must pass the digest, pressure and memory checks. A report failure leaves the committed hour intact.

## Memory policy

The scheduler samples macOS pressure, swap and free plus inactive pages, and [Ollama resident sizes](https://docs.ollama.com/api/ps). Missing telemetry, elevated pressure, less than 2 GiB of available memory or swap growth of at least 1 GiB since the first sample stops scheduling. Other applications can affect all these readings. Close unneeded workloads before resuming. Model changes and deadline checks occur between batches. A request already in progress can run past a deadline.

One model group runs at a time. The scheduler explicitly releases the previous study model when switching groups. The last group uses the selected keep-alive duration. A zero setting can remove it before the memory sample. In this case memory is unknown. For cold models the first request runs alone. Warm groups support one to four concurrent requests, reduced when headroom is tight. A daemon may serialize requests even if GENESIS submits them together. GENESIS starts its own daemon with one parallel slot by default. See the [Ollama FAQ](https://docs.ollama.com/faq) for daemon settings.

Before each batch, the baseline is the larger of the estimated footprint (1.25 times download bytes plus 2 GiB) and the largest observed resident size. Each additional 4,096 context tokens across parallel slots adds a proportional 2 GiB allowance. The scheduler reserves 2 GiB for other processes and accounts for the currently loaded model. An optional GiB ceiling applies to total Ollama resident model sizes. These heuristics and periodic samples can miss transient peaks. They cannot enforce an OS-level allocation limit.

The [chat API](https://docs.ollama.com/api/chat) receives the configured context length and [thinking preference](https://docs.ollama.com/capabilities/thinking). Model support varies. Off requests false, which can resolve to a low level on models unable to disable thinking. Never infer that two architectures used equal reasoning effort. The gateway retains only final content and timing or count metadata.

## Probe design

One benchmark runs the same ten independent situations twice with a 4,096-token context, 192 predicted tokens and a temperature of 0.7. Four goals check consumption, gathering, movement and giving. The other six check a destination stored only in ranked recall, responding to a peer's need, settling a pending trade, following an existing plan, generosity under a specified value and changing course after a failed action. These are narrow one-turn proxies. They cannot establish stable traits or general intelligence.

All calls count toward the denominators for schema reliability, engine acceptance and goal completion. The most frequent action share uses valid responses only. Output throughput uses elapsed inference time including retries. Prompt and decode rates use Ollama's reported durations. Time to first token measures the first nonempty visible content chunk, excluding hidden thinking. Load duration is server-reported and can include warm-cache overhead. Memory is the largest post-call sample. Rerun the benchmark after changing versions.

Recommendations require safe hardware estimates, matching model versions and positive measured goal completion. Quality combines 65% goal completion, 20% schema reliability and 15% mean social, negotiation, personality and planning success. Speed divides the fastest eligible mean latency by each latency. Memory divides the smallest eligible sampled footprint by each footprint, falling back to estimates if necessary.

| Profile | Quality | Speed | Memory |
|---|---:|---:|---:|
| Performance | 25% | 75% | 0% |
| Balanced | 80% | 15% | 5% |
| Intelligence | 95% | 5% | 0% |

## Local validation

On Apple M5, 32 GiB unified memory, the native inventory showed only `llama3.2:1b` (Q8_0, digest `baf6a787fdffd633537aa2eb51cfd54cb93ff08e28040095462bb63daf552878`). Initial available memory was 13,680,541,696 bytes with normal pressure and 2,376.06 MiB swap used. These readings vary with host activity.

The repeated benchmark produced 20 valid, executable actions in 20 calls, 6 goals met and zero failed calls. Goals met by probe were instructions 2/8, memory 1/2, social 2/2, negotiation 0/2, planning 0/2, generosity 1/2 and recovery 0/2. One action accounted for 75% of responses. Mean latency was 665.86 ms, first visible content 59.64 ms and mean reported load 0.45 ms. This was a warm run. Throughput was 69.31 output tokens per wall second, 76.14 decode tokens per second and 8,833.09 prompt tokens per second. Maximum sampled model residency was 1,510,389,841 bytes.

A separate in-memory study with seed 41, three adults, storehouses and institutions enabled, two hourly decision rounds and serial inference took 5.242 seconds. All six actions settled, four gathers and two moves. Pressure remained normal and swap readings were stable at 2,491,479,490 bytes. Neither validation changed saved preferences, experiments or manager scores. Run the manager benchmark to qualify the current model version.

Only Llama was installed at the initial check. See [subsequent native validation](munin.md) for the expanded inventory and remaining limits. Synthetic scheduler tests cover grouping, recovery, digest changes, concurrency and memory stops.

## Coordination across native worktrees

An overlapping local validation interrupted the [two-model integration pilot](local-pilot.md). Updated native GENESIS processes sharing a user and temporary directory now take an advisory file lock for a study inference batch, explicit scheduler release, benchmark, observer job or ordinary native agent request. A competing caller receives a busy error and can resume after the holder exits. The OS releases the lock on process termination. The empty file is reused. Parallel requests inside a single study batch remain supported.

This does not coordinate old versions, independent Ollama clients, containers with separate temporary directories or other OS users. Keep one active simulation writer per run. A model could be released between batches. Check memory and benchmark results again after interference.

### Handling mapped model memory

The native Ministral 3 8B benchmark returned a maximum Ollama size of 1,398,517,266 bytes for a roughly 6 GB artifact. Host memory readings changed by more than that sample. Treat daemon sizes as partial telemetry. The scheduler retains the full cold-start estimate when checking a model. When a resident assignment fails this check it unloads the model once and retries admission for up to five half-second intervals, allowing time for the host to release pages. It also allows the same bounded wait after switching models. Elevated pressure, missing telemetry, swap growth, deadline or digest checks still stop the round.

The three-adult Ministral pilot recovered from an admission stop and replayed all three checkpoints with six accepted decisions. A separate custom 24-hour trial with one Llama, one Qwen and one Ministral actor reached hour 20 before another memory stop. On resume it completed all 25 checkpoints. Offline replay verified 18 decisions, six per actor. Four moves and fourteen gathers settled. Peak reported host swap was 2,368.06 MiB for all three groups. These short trials include recovery overhead and cannot establish long-run stability.
