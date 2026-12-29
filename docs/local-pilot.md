# Experiment 002 · Two-model integration pilot

This is a custom control and one mixed run. The full reference design calls for four participants from each of five models. These results only establish that the installed pair can share an Island run on this host.

Both runs used twenty adults, English, seed 41 for both world and assignment, 4,096 context tokens, reasoning off, serial model groups and two rounds at hours 1 and 13. The same twenty identities began each world together on the beach. All decisions and all 25 checkpoints in each run were verified by offline replay. The control was paused after the first hour and resumed. Both arms reached hour 24.

| Arm | Local model | Adults | Accepted / opportunities | Accepted actions | Mean recorded latency | Peak sampled residency |
|---|---|---:|---:|---|---:|---:|
| Control | Llama 3.2 1B | 20 | 36 / 40 | 32 gathers, 4 moves | 1,002 ms | 1,440 MiB |
| Mixed | Llama 3.2 1B | 10 | 18 / 20 | 16 gathers, 2 gifts | 1,059 ms | 1,440 MiB |
| Mixed | Qwen3 8B | 10 | 20 / 20 | 16 gathers, 4 messages | 4,043 ms | 4,825 MiB |

The installed digests matched the [registry](../manager/registry.py) for llama3.2:1b and qwen3:8b. The control recorded 40 residency samples. The mixed run recorded 20 for Llama and 19 for Qwen. Every decision had a normal pressure sample and reported host swap use of 2,483,090,882 bytes. Samples cannot rule out transient peaks. All six rejections across the runs were unavailable gathers. Neither run settled a trade.

An overlapping local test switched models during the first mixed round. A memory guard stopped the run before settlement and preserved two successful Qwen replies. After the other process finished, the run resumed with the same assignments. Mixed elapsed time of 132.557 seconds includes interruption and restart. Control elapsed time was 42.350 seconds. These are unsuitable as a throughput comparison.

In the mixed run, the ten people reassigned to Qwen averaged 0.3 more personal items than the same people in the control. The other ten averaged 0.3 fewer items. All participants shared the environment, so changing one assignment could affect multiple agents. The sample, brief duration, contention and overlapping workload preclude a model ranking. Repeat with independent worlds, assignment seeds and matched controls after all five revisions qualify.
