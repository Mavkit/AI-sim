# Observer reports

The reporting module reads an ordered event list and the corresponding checkpoint without invoking models or changing the simulation. Use the same run and cutoff for both. The Markdown report separates facts, interpretation and hypotheses. It cites the first event in each reported category by virtual tick and actor ID. The citation identifies one example. Use the full event export to audit totals. State measurements refer to the displayed checkpoint.

## Measurement rules

- Decisions include model and routine turns. Older records without a source count as model turns. Provider errors are separate from rejections. Rejections include invalid proposals.
- Social actions count accepted messages, gifts, offers, acceptances and declines. A trade counts only when the engine successfully settles an offer. Relationship changes count recorded classification transitions, including losses. These counts do not measure motivation or emotion.
- Storehouse proposals and establishment are separate. Establishment requires a transition to a built charter. Later members joining an active storehouse do not add to the establishment count. Active institutions count built storehouses in the checkpoint.
- Resource availability sums stock at natural sites. Inventory Gini uses personal item counts with equal weight per unit and excludes shared property. It measures concentration of units without estimating purchasing power. Empty populations or all-zero balances receive zero by convention.
- Model calls count decisions sent to inference. HTTP retries appear under attempts in CSV. Token totals sum available measurements. Incomplete usage counts calls missing either token count. Budget charges can include fallback reservations and may exceed reported consumption.

## Handling exports

JSON keeps the configuration, checkpoint and original event data, including private agent records and any stored model responses. CSV contains a projection with one row per event. Settled exchange terms take precedence over proposed terms. Text controls are replaced with spaces and possible spreadsheet formulas receive a leading apostrophe. For research requiring exact message contents, use JSON. Markdown omits agent messages and model summaries. All exports should be treated as potentially sensitive.

For comparisons, account for differences in population, elapsed time, available resources and number of decisions. Outcomes from live models can differ across repeated runs. The deterministic report provides descriptive evidence only.
