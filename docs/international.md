# International Island studies

## Running a study

1. Start the native manager from the project root as described in the [README](../README.md). Use native macOS Ollama and the existing PostgreSQL service. Keep the manager bound to loopback. Use one writer per run.
2. Review [model identities, licenses and Munin conversion](models.md). Install approved artifacts individually. Run **Benchmark** for every selected local revision, including a separate observer if enabled. The repeated probe must have a positive measured response time and at least one accepted decision. This minimum verifies basic operation only. Inspect failure rates, goal results and memory before interpreting any run.
3. Choose **New trial → International studies**. Select the design, edit model tags and counts, and choose a duration. Use the seed and inference controls to set the world seed, independent assignment seed, language, decision interval, context, concurrency, memory and token caps. Set a local stopping time if needed. The default is English, one decision per adult every four hours and serial local inference. The maximum run length is 8,760 virtual hours.
4. **Check models and estimate** validates installed digests and benchmark evidence. Expand each estimate to inspect the assignment list. Changing inputs requires another preview. The estimate initially sums measured benchmark latencies for the planned calls. Once at least five calls and one full round of samples are available, the manager uses up to 500 recent call latencies from matching unbranched study runs. Matching requires the same protocol, population, group counts, pinned versions, language, context, reasoning, decision interval, observer, keep-alive and concurrency. This incorporates observed model switching. The estimate remains serial and omits idle hours and observer work. Actual time varies with context, model loads, memory pressure, parallelism and observer work. A deadline can interrupt a round. Requests in flight may finish after it. The deadline is absolute and preserved on resume.
5. **Create paused study** records independent worlds. Select one, then step, start or pause it with the existing controls. Start each arm separately. The manager advances as quickly as the scheduler permits. For headless execution use the native environment and the same database with `python -m genesis resume RUN_ID --hours 24`. Resume only after the previous writer has stopped. The CLI also supports replay, export and fork. No study accepts a provider alias, even with external permissions enabled.
6. Inspect the [model comparison](comparison.md). Save comparison JSON alongside the complete run export, including private histories. The **Benchmarks** panel shows fixed preflight scores for goals, memory, personality, social reasoning, planning, negotiation and recovery. These are separate from observed behavior. Use the existing evidence tools to compare runs, branch at a checkpoint, schedule a stock change and export evidence. Preserve the original run ID and compare identical windows.

## Designs

| Design | Default worlds |
|---|---|
|001 Baseline|One with twenty GPT-OSS 20B agents|
|002 International|One with four agents each for Llama 3.2 1B, Qwen3 8B, Ministral 3 8B, Munin Ministral 8B and GPT-OSS 20B|
|002B International · Granite|The four shared groups from 002 plus four IBM Granite 3.3 8B agents in the GPT-OSS slots|
|002C International · Gemma|The four shared groups from 002 plus four Google Gemma 3 4B agents in the GPT-OSS slots|
|002B-smoke and 002C-smoke|One day with one adult per model in the corresponding variant|
|003 European|One with ten agents each for Ministral and Munin|
|004 Parallel|Five homogeneous worlds of twenty each. Each model receives the sum of all group counts in its own world.|
|005 Crossover|The same allocation as 002 and a second arm with every person switched. A majority group would prevent complete crossover.|
|Smoke|One day with one agent per model|

Use the same world seed across arms. Assignment shuffling uses a separate random stream. In crossover the second allocation rotates the shuffled assignments by the largest group size. Repeat across assignment seeds to vary pairings. The research group, model tag, country, parameter count and hypothesis stay outside the prompt. Pretraining, model self-identification and conversation may still reveal identity.

Every adult starts on the same beach with two food and two water units, basic survival information, independent memory and no predefined affiliations. Natural supplies are finite. Urgency saturates at 100 in the existing needs model. Long periods after depletion measure behavior under scarcity. They cannot establish mortality or long-term ecological viability.

Study worlds permit voluntary invitations between local adults. An invitation names a proposed relationship or practice and terms. A different adult must agree on a later turn within 48 hours. Either party may leave independently. Romance, marriage, chosen family, alliances, truces, beliefs, traditions and commodity currency conventions are bilateral agreements. No action mandates affection, creates children, mints money or overrides inventories, charter rules or barter. A truce does not erase private appraisals.

## Matched local alternatives

The original 002 design retains GPT-OSS. Select 002B for [IBM Granite 3.3 8B](https://ollama.com/library/granite3.3:8b) (Apache 2.0) or 002C for [Google Gemma 3 4B](https://ollama.com/library/gemma3:4b) (Gemma Terms of Use). Both use text prompts. The Gemma download includes its vision projector. The Model Manager checks each five-model set independently against the pinned [registry](../manager/registry.py). A new registry entry cannot change a default assignment.

For each variant, run the two-round benchmark, then a custom two-hour trial with three adults on the new model and one hour between turns. After verifying replay, select the corresponding smoke design. Keep the same world and assignment seeds, English, four hours between turns, a 4,096-token context, serial calls and no observer. Each model receives six decisions in 24 hours. Use the validation export to check 25 checkpoints, 30 decisions, assigned versions and the reference allocation. Compare the two smoke runs using matched agents. The same identity switches between Granite and Gemma, while the other four keep their assigned models. Interactions can affect every participant. One actor per model cannot establish comparative ability.

A completed variant does not qualify the original GPT-OSS design. Review memory, elapsed time and decision validity before approving seven- or thirty-day trials.

## Evidence and limits

Enable a benchmarked local observer by entering its exact tag. GPT-OSS 20B is the suggested initial candidate if memory and benchmarks permit. The default keeps automatic commentary off. Scheduled reports cover completed days and the full final interval. Failed analysis can be retried separately. Check every interpretation against the cited measurements and raw events. Do not equate simulated emotions with consciousness or use developer country as an explanation.

Compare multiple seeds and matched controls. Record personality, skills, language, location, prompt and protocol versions, quantization, architecture, training lineage, reasoning level and context. Pair environmental branches with an unchanged control. Report missing calls, exposure time, population and uncertainty. A comparison between the two Ministral derivatives is confounded by different training and possibly different conversion methods. A single run cannot establish superiority. Free-form goal achievement, originality, motivation and business profits without common prices require a separate scoring protocol.

The Outsider and The Rivals remain design records only. Future activation requires explicit approval and spending limits through the [provider safeguards](providers.md). No remote model identifiers or additional privileges are assumed.

## Rollout evidence

See the [three-arm two-model pilot](local-pilot.md) and [replay and matched-agent checks](comparison.md) for additional validation on the main dashboard.

- Stage 1 and part of stage 2 passed for Llama on the M5. See [measured results](scheduling.md). A second independent 20-call validation achieved 20 accepted actions, five immediate goals, 656.26 ms average latency and 48.63 ms to first content. A three-agent two-hour manager trial with that local model also acting separately as observer took 11.44 seconds including reporting. All six decisions settled, replay matched three checkpoints, comparison returned three participants and the scheduled observer report was retrievable. This used disposable PostgreSQL and temporary manager settings. Citation checks do not establish narrative accuracy.
- Llama, Qwen, Ministral and the [verified Munin conversion](munin.md) completed individual pilots. GPT-OSS is installed but did not meet available-memory preflight. No alternate model was substituted.
- Automated fixed-response simulations cover the five-agent day and the twenty-agent seven- and thirty-day schedules with daily checkpoint reloads. These test allocation and fairness only. Live stages 3–5 and the first genuine international comparative report remain blocked until all five models qualify. Run each model alone before the mixed day, then review stability and measured elapsed time before progressing.
- Stage 6 supports 90 and 365 days. Obtain approval before starting an extended run. Budget storage for hourly checkpoints, retained responses and PostgreSQL overhead separately from downloaded weights.

### Matched timing calibration

A subsequent custom one-day pilot used one Llama and one Qwen agent with four hours between decisions. It completed in 44.85 seconds with 12 accepted gathers and replay matched all 25 checkpoints. Both received six turns. Sampled model sizes reached 1,440.42 and 4,824.92 MiB respectively. Host swap readings reached 2,368.06 MiB. This pilot does not establish social differences or five-model stability.

The initial serial estimate based on the two short benchmarks was 16 seconds. The measured pilot calls averaged 1,982 ms for Llama and 5,383 ms for Qwen including model loading. The revised estimator produced 45 seconds for a repeat using the same 12 observations. This is an in-sample calibration. Test predictive accuracy on independent repeats. Studies without matching history still use benchmark timings, which may substantially understate elapsed time.

### Measured 002B and 002C pilots

Both designs completed a 24-hour smoke test on an Apple M5 with 32 GiB unified memory using native Ollama. The [recorded measurements](../benchmarks/002bc-m5.json) cover the two new benchmarks, individual controls and both mixed runs. They use the pinned versions in the registry. Shared models had already passed their individual checks.

| Design | Fifth model | Accepted probes | Probe goals | Mean probe latency | Mixed day elapsed |
|---|---|---:|---:|---:|---:|
| 002B | Granite 3.3 8B | 20/20 | 16/20 | 2,224 ms | 146.0 s |
| 002C | Gemma 3 4B | 20/20 | 12/20 | 1,251 ms | 117.2 s |

The two-hour controls each completed six actions. Granite gathered five times and moved once. Gemma gathered six times. Both mixed runs used world and assignment seed 41. Offline replay matched 25 checkpoints per world. All 30 decisions per world were accepted. Every recorded pressure sample was normal and host swap samples read zero. Samples cannot exclude transient peaks. The short-probe estimates of 59 and 53 seconds substantially underestimated elapsed time.

Only one actor changed models. The Granite actor gathered five times and moved once, while its Gemma counterpart gathered six times. One shared Ministral actor also behaved differently. The remaining three actors kept the same action counts. Neither world contained a trade or gift. These runs verify execution and matching. A single seed, a shared environment and stochastic sampling limit behavioral conclusions.
