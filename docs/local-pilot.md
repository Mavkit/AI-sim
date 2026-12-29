# Experiment 002 · Two-model integration pilot

This is a comparison of two custom controls and one mixed run. The full reference design calls for four participants from each of five models. These results only establish that the installed pair can share an Island run on this host.

All three runs used twenty adults, English, seed 41 for both world and assignment, 4,096 context tokens, reasoning off, serial model groups and two rounds at hours 1 and 13. The same twenty identities began each world together on the beach. All decisions and all 25 checkpoints in each run were verified by offline replay. Both controls were paused after the first hour and resumed. All three arms reached hour 24.

| Arm | Local model | Adults | Accepted / opportunities | Accepted actions | Mean recorded latency | Peak sampled residency |
|---|---|---:|---:|---|---:|---:|
| Control | Llama 3.2 1B | 20 | 36 / 40 | 32 gathers, 4 moves | 1,002 ms | 1,440 MiB |
| Control | Qwen3 8B | 20 | 36 / 40 | 29 gathers, 7 messages | 3,947 ms | 4,825 MiB |
| Mixed | Llama 3.2 1B | 10 | 18 / 20 | 16 gathers, 2 gifts | 1,059 ms | 1,440 MiB |
| Mixed | Qwen3 8B | 10 | 20 / 20 | 16 gathers, 4 messages | 4,043 ms | 4,825 MiB |

The installed digests matched the [registry](../manager/registry.py) for llama3.2:1b and qwen3:8b. Each control recorded 40 residency samples. The mixed run recorded 20 for Llama and 19 for Qwen. Every decision had a normal pressure sample and reported host swap use of 2,483,090,882 bytes. Samples cannot rule out transient peaks. All ten rejections across the runs were unavailable gathers. No run settled a trade.

An overlapping local test switched models during the first mixed round. A memory guard stopped the run before settlement and preserved two successful Qwen replies. After the other process finished, the run resumed with the same assignments. Mixed elapsed time of 132.557 seconds includes interruption and restart. Control elapsed times were 42.350 seconds for Llama and 159.064 seconds for Qwen. These are unsuitable as a throughput comparison.

In the mixed run, the ten people reassigned to Qwen averaged 0.3 more personal items than the same people in the Llama control. The other ten averaged 0.3 fewer items. All participants shared the environment, so changing one assignment could affect multiple agents. The sample, brief duration, contention and overlapping workload preclude a model ranking. Repeat with independent worlds, assignment seeds and matched controls after all five revisions qualify.


Restoring the Llama control at hour 23 and setting spring water to zero at hour 24 changed only the fork. Both parent and child passed replay. There was no subsequent decision in that window.

The first local observer reversed two comparisons despite citing real keys. Observer v2 computes the observations from event totals and asks the local model only for follow-up questions. In the mixed arm, engine acceptance was 90% for Llama and 100% for Qwen. The recorded cooperative action fractions were 10% and 0% respectively, both cooperative actions being gifts. The word acceptance describes successful execution by the engine.

## Separate barter capability check

[Two adults at a harbor](../experiments/barter-probe.json) began with complementary supplies and explicit goals involving fair exchange. This uses ordinary sequential settlement. It is excluded from the three study runs. The first Qwen trial yielded six messages and no transactions. A second trial with the same goals and `"decision_style": "menu"` yielded four offers and two acceptances. Both trials replayed all four checkpoints. Across the second trial the combined inventories remained three food and three water. Neither condition forces acceptance. These single observations motivate further replication and cannot establish an effect of prompting.
