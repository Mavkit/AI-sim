# 006 · The Five Civilizations

Open **New trial → International studies → Research design → 006**. Select
**Technical Smoke Test** first. Every row represents a founding population.
Edit one population field to change all rows. Add or remove rows for two to
eight islands, up to 100 founders in total. Repeated local tags are allowed.
Default A through E are Llama 3.2 1B, Qwen 3 8B, Ministral 3 8B,
Munin Ministral 8B and GPT-OSS 20B.

| Preset | Per island | Hours | Growth |
|---|---:|---:|---|
|Technical Smoke Test|2|24|Off|
|Small|5|720|Optional|
|Standard|10|8,760|Optional|
|Grand|20|87,600|Optional|
|Custom|1–50|1–87,600|Optional|

Check models and estimate, inspect tags and digests, then create a paused
study. Native Ollama, the registry and repeated local benchmarks must agree.
No missing model gets replaced. Keep the daemon local-only. The optional daily
and final observer needs its own benchmarked local tag. Allow time and disk
space for full prompt records, checkpoint writes, inference and model switches.
With four-hour rounds Grand can require 2,190,000 founder decisions. Its
throughput and storage requirements have **not** been validated.

**Start** runs until a limit or pause. An advance of one day, month or year
requests 24, 720 or 8,760 more hours. Extended starts require confirmation.
**Pause** commits the current hour. **Stop at last checkpoint** lets active
calls finish and stops before the next inference batch. Uncommitted answers
remain in the local scheduler journal for resume. CLI resumes over 24 hours
require `--approve-extended`.
Every hour is saved automatically. In **Inspect runs**, select a checkpoint
and fork it for a writable restoration or fork hour zero to repeat. A stock
change on a fork is recorded next hour. The original stays unchanged. For
strict observation use GENESIS_READ_ONLY=1. No interventions are scheduled
by default. The original real-world deadline carries over to a fork.

## Rules and interpretation

- Each island has six terrain sites. Area scales stock and mineral deposits.
  Dry conditions halve water stocks. Rough conditions double passage time.
  The world seed determines site identifiers, coastal order and matched
  founder attributes. The assignment seed permutes starting coasts. Keep
  both fixed and reorder tags for crossover. The terrain graph is symmetric,
  with initially vacant inland sites. Mineral deposits at mountain sites can supply
  material costs in custom capability rules.
- At each round, eligible adults perceive private snapshots before any
  action resolves. Seeded order breaks contention. A confirmed gather
  routine may replace one call. Infants, deceased agents and people in
  transit do not take turns. Messages are claims. A shared map is reported
  information. Visited sites require physical presence. The geographic
  filter unions living members' visits. Stock and residents are hidden after
  members leave a site. This view never changes agent contexts.
- A design has a free title, short function and test description. The
  registry maps supported functions to effort units. For example, entering
  `{"storage":3,"agriculture":2}` replaces the registry for that study.
  Alternatively, a rule such as
  `{"storage":{"effort":2,"materials":{"wood":1,"mineral":1},"skill":"carpentry"}}`
  requires carpentry for each test. Each test or production action spends
  the listed amounts atomically. Mineral costs come from the current deposit.
  A local helper with the required skill can contribute. Revisions link to
  their source and restart testing. The config freezes these rules. Unmatched functions remain unsupported.
  Adding a label cannot install new physical behavior. Default tests consume one wood
  per action. Helpers must be present. Seeded tests can fail. Production
  costs another wood. Repeated production or manufacturing establishes a
  method. Teaching requires a local peer, who must still produce it.
  A seller can also offer a method privately for a resource. The buyer
  must accept at the same site within 48 hours. Payment and teaching
  occur together. The engine records adoption on first production.
  Tools improve validation odds, energy increases effort, construction
  reduces settlement cost and agriculture converts water into food in fields.
  Communication expands shared map records. Test prose is evidence of intent,
  never executable. The engine does not evaluate engineering plausibility
  beyond these abstract functions and costs.
- Water transport permits a solo east or west trip on the coastal ring.
  Travel consumes food and water and takes simulated hours. Storage extends
  range, preservation reduces provisions, navigation improves reliability.
  An unsuccessful trip returns to departure. First contact requires actual
  co-location across founding groups. The first accepted directed response
  from the recorded witness is tracked separately. Nobody else learns
  automatically. Disputes can end by truce, yielding or a resource-costed
  contest. Control is a recorded site claim. Defense changes abstract odds.
- Agreements bind participants. Union and trade links, ratified organizations
  and shared settlements can span origins. The comparison shows a community
  name when a majority of living members use that name in active naming
  pacts. Founding IDs persist for attribution. There is no whole-population
  sovereignty or annexation model.
- Family requires a mutual adult pact. Growth additionally requires a
  parent action, co-location, room under the cap and a biological year
  between births per parent. Descendants copy one parent's skill, traits
  and one value, with empty personal memory. Choose initiator, partner or
  seeded random inheritance. Model routing uses the selected parent's
  founding group. Accelerated aging is a confound. At natural speed a
  newborn cannot reach adulthood within ten years. Age drives mortality.
  Needs alone do not kill. The three-digit identity space also limits births.
- Shared-world comparison groups agents by origin, including repeated
  model tags. Living counts exclude deaths. Existing model means include
  inactive members. Exchange and migration lines link origins or settlement
  coasts, not measured journeys. Timelines page through matching events in groups of
  100 per origin. First occurrences are based on the unfiltered history.
  Use raw JSON for prompts, proposals, responses, usage and full evidence.
  Dashboard JSON and CSV stream from one committed checkpoint. Markdown
  and metrics use a single pass through the log. The comparison scans
  history, so it can slow down as a run grows.

New studies use archipelago-v2/006. Earlier v1 records keep their original
rules and observation format. The v2 export includes the system prompt,
per-decision user payload, recorded response and model telemetry.
Use **Compare model groups → Verify replay and turn eligibility** for
checkpoint and model provenance checks. **Match agents across studies**
compares founders from independent trials with matching initial states.
Descendants and travelers can have different turn counts. Eligibility follows
age, presence and the shared schedule. Observation logs show conditions,
collaboration and teaching links. They do not establish what caused an idea.
Recorded replay re-applies actions and compares every checkpoint. Live local
inference can vary with model build, hardware, sampling, context truncation and
scheduling. Keep the runtime revision with exported evidence. Pretrained
knowledge, capability matching, action menus, finite stocks, runtime limits
and random resolution constrain behavior. The study measures application of
knowledge. It cannot establish consciousness, national behavior or model
superiority. No score or discovery deadline is defined.

## Validation status

The deterministic suite covers model routing, equivalent starts, isolation,
unsupported and failed proposals, production, teaching, passage, encounters,
voluntary dispute, peaceful rest, birth limits, routines, approval, pause,
fork, recorded replay and export. Simulated test actions are fixtures.

An early two-island check with two Llama and two Qwen agents took 8.97 seconds
for one round including scheduler overhead. All four proposals were accepted
and recorded replay matched. Later three-model checks hit the native memory
guard. Munin and GPT-OSS were unavailable at preflight. A complete five-model
smoke test and sustained resource measurements remain release gates.

During PR review, a separate four-agent Llama and Qwen control on the v2
development branch took 11.35 seconds. All four decisions were accepted
and recorded replay matched. The three-model attempt stopped at the
Ministral memory check. Scheduler retries retain the original memory,
pressure, swap and model-version safeguards.

After merging the shared cold-start retry from PR #35, a three-island v2
control completed one round in 28.88 seconds. Two agents each used Llama 3.2
1B, Qwen 3 8B and Ministral 3 8B. The engine accepted five gathers and one move.
Recorded responses reproduced the final state and ordered events. Reported host
swap was 2,485,450,178 bytes throughout the six samples. Ollama can underreport
mapped memory, as explained in [scheduling](scheduling.md). This short control
does not establish sustained throughput or five-model compatibility.
