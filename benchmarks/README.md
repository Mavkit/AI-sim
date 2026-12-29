# Island engine measurements

Apple M5, 32 GiB unified memory, arm64 Python 3.12.16. Run `python -m benchmarks.island` from the repository root. Three sequential 24-hour repetitions per size using seed 41, one turn per actor per hour. [Raw observations](apple-m5.json) include all wall times.

| People | Decisions | Median wall seconds | Largest snapshot in bytes |
|---:|---:|---:|---:|
|5|120|0.019|21,966|
|20|480|0.121|170,448|
|50|1,200|0.270|403,804|
|100|2,400|0.603|899,907|

The synthetic provider sends changing neutral messages to visible peers and rests when alone. Timing covers scheduling, perception, validation, interaction, bounded memory, JSON serialization each hour and deserialization with equality checks once per day. It excludes PostgreSQL writes, event log storage, network, UI and model inference. Snapshot size measures uncompressed JSON bytes. These measurements cannot predict live-model throughput.

A [single longer run](annual-m5.json) with `python -c 'from benchmarks.island import trial; print(trial(20, 8760))'` completed 175,200 decisions and 365 successful daily round trips in 58.73 seconds. The 8,760 snapshots totaled 1,524,310,696 serialized bytes. The largest was 174,823 bytes. This checks virtual time progression and daily state recovery, leaving real-time endurance and storage testing open.

## Separate native inference observations

Four individual probes with local llama3.2:1b returned four structurally valid decisions. Two achieved the immediate goal. Mean latency was 684 ms with 68 output tokens per wall second and a maximum sampled model size of 1,510,389,841 bytes. These are single-session observations. The same model chose gathering 19 times and rest once during a 20-person initial round. A later four-person trial across four hours recorded 16 gathering actions including one cached repetition, eight reflection records and zero trades or conversations. Do not infer failure or emergence of institutions from these short trials. Controlled tests establish the mechanics independently.

## Trading post prompt pilot

Two four-hour runs on the same native llama3.2:1b installation used [the trading post](../experiments/commons-study.json), seed 71, six colocated adults and goals that include trade and collective management. Both verified all five checkpoints by replay. These local IDs identify private evidence on the research machine.

| Decision style | Run | Accepted actions | Ratified at hour 4 |
|---|---|---|---|
| Standard | `44a42c4a-abd6-4d74-a966-e1175dc7d398` | 12 gathers | 0 |
| Menu | `e8c5fbce-7a33-4c29-8bc5-259217bdc472` | 6 charter proposals, 6 enlistments, 1 gather | 2 clubs, 1 council, 1 enterprise |

An interaction triggered an extra decision in the menu run. Two more enterprise proposals remained pending. Each condition has one sample. The menu changes multiple prompt features and sampling is stochastic. This pilot motivates replication and does not establish causality or spontaneous formation in an unprimed population.
