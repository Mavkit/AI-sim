# Private memory

Each agent owns a separate memory in its world checkpoint. The engine supplies direct site observations and personal outcomes. A successful interaction can also deliver an event to the recipient. A message enters memory as a report attributed to its sender. Reports cannot update observed stock, routes or other agents' records. The observer can inspect each record, so keep checkpoint exports private.

## Retention and consolidation

- A visit replaces the agent's previous observation for that site. At most 16 sites retain a timestamp, routes and available quantities. A later change elsewhere remains unknown until another visit. Live perception supplies the current site.
- The last 32 distinct episodes describe personal attempts and outcomes, reported speech and received interactions. Repetition updates a count, latest tick and peak simulated urgency. Matching uses source, location, action, outcome, target, sender, resource, requested payment and message. A rejected transfer and a successful transfer stay separate.
- Private plans, decision summaries and model responses do not enter ranked episodes. Working memory and reflections have separate retention rules. Invalid responses lacking an action have no episode. The event log remains the source for detailed chronology.

## Ranking

Recall selects up to six records across the two collections. Each record gets up to four points for the fraction of distinct goal terms matched, plus a recency score of `2 / (1 + age_in_hours / 24)`. Episode bonuses include two for social interactions, one for other unsuccessful actions, one for matching the current location, two for a visible participant and up to one for simulated urgency. Ties use the latest tick, followed by stable insertion order. Direct observations and episodes are returned as separate ranked lists.

This deterministic local approach uses case-insensitive word overlap and a few English stop words. It cannot infer synonyms or verify the truth of reports. Ranking weights and retention limits are design choices, and they may bias which experiences influence later actions. Urgency represents simulated state and does not establish subjective experience.
