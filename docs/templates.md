# Experiment templates

In the Observer, choose **New trial**, select a **Scenario** and review the seed, duration and decision limit. Keep organizations enabled to study the seeded businesses. To compare models, apply a different model to the entire experiment before creating each trial.

These JSON files also work with the CLI. Choose an installed local model and a short first run. The example assumes the lab image is built and native Ollama is available.

```sh
docker compose run --rm -T lab run --config experiments/smallville.json --hours 4
```

Use `resume RUN_UUID --hours 24` with the same launcher to advance another day. All five templates use a four-hour decision interval, allow reactions to messages and cap decisions at population multiplied by duration in hours. The cap covers up to one decision per adult per hour. Live inference may take substantial time. Lower `max_decisions` for a smaller budget, keeping enough decisions to reach any scheduled events.

| File | Conditions | What to examine |
|---|---|---|
| [smallville.json](../experiments/smallville.json) | 25 adults, four residential rows, a town square and two operating businesses. Bread Circle and Timber Works each begin with three members and in-kind reserves. | Compare conversations within and across starting neighborhoods. Track where new reciprocal ties appear. |
| [mars.json](../experiments/mars.json) | Eight colonists at five connected facilities. The ice plant water stock becomes zero at hour 24. At hour 49 it is set to 18 units. | Compare water sharing, consumption and unmet needs across the three periods. Duplicate the file and remove interventions for a control. |
| [corporation.json](../experiments/corporation.json) | Ten adults, including five initial members of Meridian Supply. The firm starts with 18 food, 14 water and 12 wood at the exchange. | Track staffing, leadership, orders and treasury balances by good. Separate member contributions from sales proceeds and job output. |
| [tribes.json](../experiments/tribes.json) | Two disconnected settlements of six adults each. The ridge has more food, the basin more water. A two-way link opens between the passes at hour 25. | Measure time from opening to first encounter, then cross-settlement trade and social ties. Change the connection tick or set `connections` to an empty list to preserve isolation. |
| [challenge.json](../experiments/challenge.json) | Twelve adults, equal endowments, three per site and no existing institutions. | Compare accepted actions, voluntary transfers, resource distributions and charter formation across local models. |

## Matched model trials

Use two separate runs with the same configuration. The following models are examples. Download them through the Model Manager only after approval.

```sh
docker compose run --rm -T lab run --config experiments/challenge.json --model qwen2.5:3b --hours 48
docker compose run --rm -T lab run --config experiments/challenge.json --model llama3.2:1b --hours 48
```

Each invocation starts a separate world. This file has no per-agent overrides, so the model flag changes every agent's provider assignment. Save both run IDs and export each result. Repeat with several matched seeds. A seed controls initialization and scheduling. Sampling, model availability and runtime differences can change later trajectories. Check inference failures and completed hours before comparing outcomes.

## Interpretation limits

- Placements specify where adults start. Residential rows are shared locations. Backgrounds and initial goals provide context without enforcing occupations, kinship, employment or scripts. Skill names use the shared engine vocabulary.
- Enterprise funding is simulated inventory. Prices and wages are one-for-one exchanges of distinct goods. Include open escrow when reconciling balances. Valuing the portfolio as monetary profit would require additional assumptions.
- On Mars, wood denotes salvaged structural material. Scheduled changes affect public water at one facility only. The scenario abstracts physical life support, distance and atmospheric hazards. Unmet needs do not cause death.
- In the two-settlement experiment, the access change alone is scheduled. Residents decide whether to travel or communicate. Use each agent's initial site to define origin when comparing groups.

## Prompt comparison

The default `decision_style` is `standard`. **Describe available actions** selects `menu`. This treatment uses a shorter system prompt, removes the needs scale explanation and ends the observation with legal verbs and the current goal. It changes several aspects of the prompt simultaneously. Neither condition changes the validator or directly chooses a behavior.

Disabling organizations removes seeded firms and their funds. This changes both initial assets and institutional access. Duration must include scheduled changes. The dashboard uses the local model settings when creating the run and freezes the resulting configuration.
