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

## 006B · Social development

After 006 finishes, open the updated manager and choose **New trial → International studies → Research design → 006B**. **One week · 20 per island** sets 168 hours with growth off. Keep seeds at 41 and four hours per round. Use the same model order as the seven-day 006 run, with Gemma 3 4B on E. The [saved study request](../experiments/studies/006B.json) records the five reviewed revisions for the manager's POST /api/trials endpoint. It creates a paused study. The manager checks local model eligibility again at creation.

Each island begins with the same mix of ten ambitions and individual social preferences. These are starting interests. Agents can revise goals, refuse invitations or work alone. No leader, dialogue, discovery or voyage is scheduled. Contact eases loneliness, repeated or supportive interactions can strengthen belonging, and discovery or experimentation can satisfy curiosity. These simulated scores describe motivations. They do not establish happiness.

When peers are visible, a scheduled model decision can include a short message to one nearby peer. These messages resolve before movement. A direct speaking action also remains available. If still together the next hour, the recipient can answer one sender or stay silent. This opportunity permits no other action and cannot trigger a chain of reply turns. When the next hour already has a scheduled round, the agent uses that round. New helpers spend project materials and contribute one extra unit of testing effort on their first assist. Existing transport, supply and travel rules apply.

Use **Watch world** for animation and **Island Reports → Conversations** for delivered messages and two-way pairs. **Society** shows social needs and acquaintances for the selected residents. Choose an earlier checkpoint to inspect prior conditions.

Compare runs at the same hour with **Match agents**. For changes from baseline, start from 006 and select 006B second. The comparison checks the original founders, seed, settings and model revisions, then replays both histories. Messages include speech alongside work. Reply turns include silence and add inference time beyond the scheduled estimate. Compare delivered messages, project assists, designs and departures alongside reply opportunities. A single pair describes the combined change and cannot isolate any one feature.

### Survival limits

Food, water and wood are finite. Gathering takes one unit from a site. Farming converts water into food under the cultivation rules. Hunger rises by four points per hour and thirst by six. Consuming one unit reduces the corresponding need by 50. Both needs stop at 100. Neither 006 nor 006B applies illness or death from deprivation. Age-based mortality is separate.

## 006C · Survival and well-being

Choose **New trial → International studies → 006C → One week · 20 per island** in the updated manager. The [saved study request](../experiments/studies/006C.json) pins the same five model revisions as the 100-founder 006 run and 006B. Growth is off. Each founder starts with two food and two water. The island layout, starting people, assignment order, four-hour rounds and 168-hour duration match the comparison runs. The 006C engine applies the following changes when it builds the world.

### Supplies and work

Each site starts at its own renewable capacity. The default resource scale uses 10% of reference food, 14% of reference water and 6% of reference wood, multiplied by a factor from 0.75 to 1.40 that varies by island and resource. The resulting quantities are in the founding checkpoint. At the end of each day, food regrows by 7% of capacity, wood by 3%, and water by 9% in fair weather, 3% in heat and 16% in storms. Rounding allows at least one unit at a depleted site with positive capacity. Regrowth stops at capacity. Minerals are finite.

A gathering action removes up to three units from the site. A local levy can collect one. Farming requires fields, agricultural technology and water. Residents can also obtain supplies through jobs, exchange, gifts and shared stores. A voyage costs provisions up front and suspends ordinary hunger and thirst increases while at sea.

### Health and happiness

- Hunger rises by two points per hour. Thirst rises by three, or four during unsheltered heat. At 50 an agent automatically consumes one corresponding item from personal inventory if available, reducing the need by 50. Agents can also choose to consume earlier.
- Rest gives sleep until the next scheduled turn, up to eight hours. Each waking hour adds three fatigue and each sleeping hour removes fourteen. A reply-only turn cannot grant extra sleep. Settling builds shared shelter. Completed storehouses also protect everyone at the site. Storm exposure rises five points hourly in the open and otherwise falls by four.
- At 85 or more in hunger, thirst, fatigue or exposure, illness rises by two per hour. Sleep without severe stress reduces illness. Rest while ill uses one available water to reduce illness by 40. Safe sleep or shelter permits gradual health recovery.
- At 100, thirst costs four health per hour, hunger two, and exhaustion or exposure one each. Illness of 50 or more costs another two. Health starts at 100. At zero the largest current source of damage is recorded as the cause of death. Age-based mortality also applies. Territorial contests decide claims without direct injury.
- Happiness is a simulated score out of 100. Health contributes 20 points, relief from hunger and thirst 15, energy 10, security 10, autonomy 10, belonging 10, low loneliness 5, a trusted relationship 5, productive activity and achievement 10, and leisure 5. Autonomy uses disputes and frustration as proxies. Agents see their scores and choose their own actions.

**Population growth** is optional for separate studies. Two adults at the same site must already have agreed to a family pact. Either may initiate a birth. Both have a cooldown of one biological year, and the living population cap applies. Newborns have no inventory. They need others to give them supplies in 006C. They begin taking turns at age 18. At the default aging rate of 365 days per year a child cannot reach adulthood in a seven-day study.

### Reading results

Open **Island Reports → Quality of Life** and select **Worldwide** or an island. Check survival alongside happiness because the averages only include living residents. Deaths are attributed to their location at death. Wealth counts personal food, water and wood equally and excludes communal stores. The report shows up to 31 daily samples with links to earlier checkpoints. The original studies show their available measures and leave unrecorded scores blank.

Use **Match agents** at a common hour for each pair of studies. The comparison verifies canonical starting conditions for each design, pinned models and replayed decisions. Deaths per founder is a fraction. Compare 006 with 006B for the social changes and 006B with 006C for the combined survival and resource changes. Neither comparison isolates the effect of an individual rule.

## 006D · Generations

After the active run finishes, relaunch the updated manager. Choose **New trial → International studies → 006D → One week · 20 per island**. The [saved 006D request](../experiments/studies/006D.json) pins the five model revisions used for the seven-day 006 comparison. This design retains 006C survival and resource rules. It starts with the same 100 founders, seeds, island layout, models and four-hour decision interval. Growth is enabled with a default cap of 150 living people. New adults and replies can increase runtime.

**Time.** The 006D calendar advances six biological years per simulated day. Its one-day aging setting uses a sixfold multiplier. The recorded effective year is four hours. A week represents 42 biological years. Children turn 18 after 72 hours and become eligible for the next scheduled round. Founders continue aging from their original ages. Lifespan defaults to 85. Resource recovery and physical needs still run on simulated time.

**Families.** Two adults must form a voluntary family pact by invitation and acceptance. Either can choose parenthood while together. Direct ancestors and relatives sharing a parent or grandparent cannot have a child together. The one-year cooldown applies to both parents. A child's generation is one higher than the older generation number of its two parents. The configured descent rule selects the founding group, model and skill. Personal traits are averaged, values draw on both parents, and the child receives a separate ambition.

**Care.** A minor follows a parent walking to a neighboring site if neither parent stays. Children do not automatically board a boat. When a dependent needs food or water and has none, a parent at the same site with available supplies provides one unit. Others can also give supplies. There is no guaranteed provision or survival.

**Inheritance.** Personal food, water and wood pass to living children. If there are none, active family partners take priority over surviving parents. Each resource is divided equally in whole units with remainders assigned in agent ID order. Heirs at the site collect immediately. Others collect once when they visit. Uncollected shares stay at the site if an heir dies. Deaths at sea and deaths without eligible heirs create no transferable estate. Offices, public stores, contracts and territorial claims are outside inheritance.

**Conflict.** Adults at the same site may dispute a claim. Yielding and agreed truces are peaceful options. An active truce blocks new contests. A contest costs the initiating adult one food. Either adult can lose. The loser has a 15% chance of immediate death and otherwise loses 30 health, which can also be fatal. A seed makes outcomes replayable. There is no scheduled violence.

**Observation.** Open **Island Reports → Generations** for living generations, active family pacts, parentage, care, inheritance collection and contests. Select a resident or event hour for details. Switch between Worldwide and an island. Check **Quality of Life** for mortality and living residents' health. Use **Match agents** at the same hour for any pair among 006, 006B, 006C and 006D. It compares founders only and counts a birth for each parent. The Generations report counts each birth once. Differences include all design changes and the shorter lifetimes of founders.

## 006E · 200 years

After 006D stops or finishes, relaunch the updated manager. Choose **New trial → International studies → 006E**. This is a fresh run with 006D’s founder traits, new names, expanded dialogue and updated design guidance. It runs for 800 simulated hours, equivalent to 200 biological years or 33 simulated days and eight hours. It does not resume the existing 006D world.

The [saved study request](../experiments/studies/006E.json) uses the same five pinned model revisions and island order as [006D](../experiments/studies/006D.json). Keep both seeds at 41, 20 founders per island, a 150-person living population cap and four hours between rounds. Growth, family care, inheritance, conflict, aging, local resources and survival follow the same rules. No new inhabitants are introduced automatically if the population dies out. The duration is the observation window. It does not guarantee 200 years of inhabited islands.

Use **Match agents** from 006D with 006E as the second study. Set the end hour to a saved checkpoint both studies have reached, at most hour 168 (year 42). Matching checks canonical founder slots, model revisions and world settings. Names, dialogue rules and design guidance change together, so differences cannot be attributed to any one of them. The comparison uses the same hours of both runs. Use **Island Reports → Generations** and **Quality of Life** to inspect subsequent generations in 006E.

### Conversations in 006E

The first 100 residents have distinct given names across all islands. Later arrivals by birth have unique full names, including a surname for IDs above 100. The seed and permanent ID determine the name. Surnames do not imply kinship.

Each hour a listener can answer the last hour’s local speakers and fellow group listeners, or stay silent. At the default interval this allows three consecutive reply hours before the next normal decision. Reply hours allow no physical work. They use additional model time. A speaker can address three neighbors together or answer up to three individually. A regular action can still include a short remark to one neighbor before movement.

Participants remember their last 12 remarks and up to 16 tagged topics, including promises, disagreements and offers. The model sees a selection relevant to nearby people. Accepting terms in conversation expresses intent only. Transfers, pacts and family formation still require the corresponding actions. Watch World shows a group remark once. Island Reports counts each delivery and shows the other listeners. A reply label marks a reply turn. It cannot establish whether the answer addressed the question.

### Technology choices in 006E

The model sees the configured technology names in its private observation and the design action accepts those exact choices. New concepts outside the registry can still be recorded as ideas. A boat uses `water transport`. The engine recognizes common variants such as `raft` and `canoe`. A placeholder target such as `test` or `site` can map to water transport when the project title explicitly identifies a vessel or water transport. Explicit registered names take precedence. The event stores the original target when it was corrected. A registry without water transport cannot unlock boats through a spelling variant.

With the saved settings a solo inventor needs two testing efforts and successful validation before production. Each test and the production action cost one wood. A collaborator can contribute at the project site. The owner can revise a failed design. Once a boat is produced, an agent on a beach can choose to travel east or west. An ordinary eight-hour voyage requires one food and one water. Existing weather, navigation and return-to-origin risks still apply. 006D retains its original free-text design targets.

## 006F · The Will to Live

Use [the saved request](../experiments/studies/006F.json) or choose **006F** in Research design. Finish or pause any active run before relaunching GENESIS.command to load the new engine and Observer. A fresh run starts with 20 adults per island and the five model versions used in 006E. Check the preview before starting. The population cap is 150.

A biological year now lasts 120 simulated hours. An adult gets 30 scheduled decisions per year, plus possible conversation replies. Adulthood takes 2,160 hours from birth. A full 200 years takes 24,000 hours and 6,000 scheduled rounds, 30 times the rounds in 006E. Allow for substantial inference time and checkpoint storage. Start with 24 hours to measure both. If the entire population dies, the run ends at that checkpoint.

Residents begin without assigned goals. On a scheduled turn they can choose, keep, replace or drop a goal. Nine personal tendencies compete with current needs. A resident sees physical warning signs, projected harm at current levels, visible distress nearby, possible local sources and dated stocks from visits. A warning interrupts an automatic gathering repeat so the resident gets to decide again. They can still ignore danger. Reaching a resource does not collect it.

Residents can remember severe danger and discover deaths locally. Loss can produce fear, grief and regret. Children can pick up known methods, traditions and examples of work from nearby parents. Family goals and agreements do not become the child's own. These are simulated signals and memories supplied to the model. The model weights stay fixed.

An explicit vessel title can correct a conflicting technology category if water transport is enabled. The original target remains in the event. Tests, production, provisions and a voluntary departure are still required.

Use **Island Reports → Society** for goals, memories, preferences and family learning. Use **Quality of Life** for outcomes. In **Match agents**, compare through a shared saved hour up to 800. Equal elapsed hours give equal scheduled opportunities for surviving adults, with very different biological ages. Several conditions changed together. A difference cannot be attributed to survival warnings alone.

### Writing and shared knowledge in 006F

Each island starts with zero inscriptions. Adults can use arbitrary printable symbols or words. The simulation supplies actions for making and using marks. It leaves their meaning, purpose, layout and social use to residents. A resident can ignore them entirely.

Each action takes a scheduled turn. Marking wood uses one inventory wood. Carving stone consumes one mineral at the site. Loose wooden pieces can be picked up, carried one at a time, taken on voyages and left elsewhere. A carrier who dies leaves the piece at the death site. Objects lost at sea cannot be recovered on land. Attaching another inscribed piece of wood fixes the assembly in place. Any visitor can add to it. Entries are permanent and retain their original author and hour.

At a site, an agent sees a rotating selection of titles and metadata. Reading reveals the message on a subsequent scheduled turn. The author can add a key explaining their symbols. Other residents can study that explanation. Each agent recalls the last three distinct entries read. Reading does not guarantee understanding, truthfulness, cooperation or compliance.

Open **Island Reports → Writing** and select Worldwide or an island. Select a milestone hour to inspect the saved checkpoint. Open an object to review its entries, readers, explanations and signatures. The archive groups entries by island of creation and shows where they are now. The milestone table credits the island where the qualifying event happened, even when a visitor was involved.

| Milestone | First qualifying event |
| --- | --- |
| Written message | A resident creates a mark on wood or stone. |
| Public information system | After two authors contribute to one fixed object, a third person reads or studies an entry there. |
| Historical record | An author writes an account citing a remembered successful action from an earlier hour. Only the reference is verified. |
| Written agreement | Two distinct residents sign the same entry. Non-authors must read or study it first. No transfer or pact occurs automatically. |
| Possible educational institution | Two distinct learners study an author's explanation at the same fixed object at least 24 hours apart. Each must study someone else's work. |

These criteria measure behavior. A recurring teaching site might be a school or simply a popular inscription. Unlinked stories and informal agreements may never trigger a milestone. The agents never see the milestone table or receive rewards for completing it.

## 006G · The Living World

Choose **006G** after reloading Genesis when the current run is safely paused or complete. The [saved study](../experiments/studies/006G.json) uses the same founders, model revisions, geography, clock, writing and social rules as 006F. Use **Match agents** at a common saved hour for founder outcomes. The ecological rules and resource distributions change together. Each model starts on one island, so a single run cannot separate the effects of the model and its environment.

### Starting conditions

In 006G, a resident keeps a goal chosen in a valid scheduled decision even when the action fails. For example, a failed shelter attempt still leaves the resident with the goal they chose. Omitting the goal keeps it, and choosing `none` drops it. Replies and malformed responses cannot change goals. The action outcome remains separate from the goal history in **Island Reports → Society**. In 006F only successful actions save goal changes, so account for that difference when comparing goal counts.

The following counts are natural stocks under the saved settings. Forage is ordinary gatherable food. Fish and other named species have separate populations. The last column counts wild chickens, goats and sheep available for domestication. All herds start empty.

| Island | Advantage | Forage | Water | Wood | Fish | Iron | Gold | Tameable animals |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| A | Fertile fields | 251 | 133 | 37 | 40 | 4 | 2 | 23 |
| B | Marine life | 38 | 177 | 59 | 94 | 10 | 3 | 20 |
| C | Forests and herbs | 96 | 113 | 67 | 40 | 4 | 2 | 23 |
| D | Fresh water and metals | 65 | 342 | 39 | 24 | 22 | 7 | 11 |
| E | Herd animals and precious ore | 71 | 58 | 49 | 35 | 17 | 12 | 42 |

### What residents can do

- Fish for fish, crabs and shellfish. Hunt wild deer, birds, rabbits, boars and untamed farm animals. Food from different sources enters the same edible inventory. Fishing skill or a net improves catch size.
- Look for berries, fruit, vegetables, grain and herbs. Plant in fields outside winter using one water. Vegetables take 12 hours, grain 20 and fruit 30. Farming skill or agriculture improves yields. Heat and winter can reduce them. Mature crops wither after 24 hours. Anyone at the plot may harvest.
- Tame chickens, goats or sheep in fields with food. Herds are local and shared. They need water and tending, can breed up to eight per species, and lose animals when neglected. Tending yields food or wool.
- Collect materials including clay, sand, stone, bamboo, fibre, iron, copper, gold and coal. Make nets, tools, clothes, fuel, shelters and dried provisions. Herbs reduce illness in this simulated world. Ordinary food stores lose half, rounded up, every 48 hours on land. Preservation technology protects the owner. Dried supplies must be opened to eat.
- Carry materials between islands and post one-for-one local trades. Listings expire after 48 hours or departure. A buyer must take the offer and both parties must still have the goods at the site. Gold has no assigned price or currency status.
- Avoid boar injuries by leaving or choosing any other action. The local observation warns of boars. Only hunting a boar after hour 24 triggers a risk roll. The chance is 25%, or 8% with defense technology. A failed hunt costs up to eight health, always leaving at least one point, and adds fear. Ordinary illness and unmet needs can still kill a weakened resident.

### Reading Island Reports → Ecosystem

Select Worldwide or one island. The report shows stocks, weather, wild population changes, regional losses, domestic herds, plots, materials, barter listings, successful actions and boar incidents. Select a daily checkpoint to review earlier conditions. The trend table retains 31 samples. The agents see local information only.

Each 120-hour year has four 30-hour seasons. Every 24 hours, wild populations experience mortality and breeding subject to habitat capacity. A breeding pair is required. Animals can migrate between suitable sites on the same island. Depleting forest wood reduces the habitat available for forest plants and animals. The last wild animal of a species disappearing from an island ends its wild population there. Domestic herds are counted separately. Summer slows water renewal, winter reduces forage, pauses wild breeding and prevents planting. These are simplified game rules for testing emergent behavior.

## 006H · The Living World with a mixed Island E

The [saved preset](../experiments/studies/006H.json) uses the five ordered islands of 006G. The 006H assignment rule replaces ten of the twenty Gemma 3 4B founder assignments on E with IBM Granite 3.3 8B. Both groups live on the same beach, use the same ecosystem and can interact on their first turn. Model identities are visible to the Observer only.

All five islands in 006H receive a local resource guide on scheduled turns. It distinguishes depleted supplies, possible sources along visible routes and actions available here. Travel takes a turn. The guide gives no live counts for distant sites. Other residents can take the last item during the same round.

Genesis checks the English summary of a proposed gathering, fishing, hunting, collecting or movement action against its immediate effect and location. A likely contradiction gives the same model one chance to reconsider using the same observation. The resident can confirm or change the choice. Only the final action and accompanying speech enter the simulation. The check can miss unusual phrasing or flag an intentional plan. It never assigns a goal.

The agent remembers up to three recent reviewed, mismatched or unsuccessful resource decisions and their results. **Agent inspector → Timeline** shows the initial summary and reason for review alongside the final decision. A remaining warning means the final summary may still conflict with the action. Review calls add time and tokens. The comparison with 006G measures both the decision changes and the Island E model mix, so it cannot isolate the effect of Granite.

The assignment seed selects ten distinct founder IDs independently of world generation. With the saved seed of 41, Granite runs Wren, Farah, Una, Pia, Yara, Xavi, Tessa, Nia, Zara and Zola. Inspect the assignment preview for IDs and pinned versions. The original descendant rule selects a parent whose model the child inherits, so the 10/10 starting split can change over time.

Use **Island Reports → Overview → Island E** to compare current residents by model, including how many have goals and how many messages they delivered to someone using the other model. Select **Match agents** to compare the same saved hour in 006G and 006H. The results separate the ten switched founders from the ten continuing Gemma founders. Both groups may be influenced by changes in their neighbors. Keep the original seeds, settings and shared model versions for this comparison.

## 006I · Learning and Cooperation

The [006I preset](../experiments/studies/006I.json) starts a fresh world with the same 100 founders, six model versions, five islands, resource distributions and biological clock as 006H. It runs for 24,000 hours (200 biological years). After the current study is paused or finished, relaunch Genesis to load the new preset. Use **Match agents** for 006H and 006I at an equal saved hour. This comparison measures the combined changes below. It cannot isolate any one feature.

Residents still choose their own goals. They can keep short steps in their plan, revise them or clear them with `none`. A valid work decision preserves the plan even when the action fails. Promises and acceptances tagged in dialogue remain available away from the group until resolved or displaced by newer commitments. An agent remembers at most six commitments, eight recent setbacks and six project observations. Work decisions show the latest three commitments and four setbacks. These memories belong to each simulated resident and never change model weights.

Nearby residents can see who carries food, water or wood, without quantities. They must choose whether to ask, share, trade, work together or do something else. The existing single reconsideration call can flag a repeated setback at the same place or another design for a visible project function. The model can keep its choice. The review can increase runtime.

The new `supply` action spends one unit of the donor’s wood on a visible local project. A project can hold up to its next wood cost. Testing, assisting or producing consumes reserved wood first. Donating does not create effort, guarantee validation or give the donor a boat. Unused donations stay with the project, including if abandoned. Regular gifts and trades still work.

After three successful actions of a given type (gather, fish, hunt or collect), a resident can take one extra unit when available. Existing stocks still limit yields. For a project function, each successful test step, assistance or production adds five percentage points to that resident’s future validation chance, up to three steps and a 95% ceiling. A failed validation earns no practice. No task, technology or social outcome is compulsory.

Open **Island Reports → Society** and expand a resident to inspect plans, setbacks, commitments, practice and remembered projects. Project details show wood donors and unused wood. To evaluate cooperation, compare actual resource transfers, successful tests and completed projects alongside proposals and conversations.

## 006J · Civilization and Scarcity

The [006J study](../experiments/studies/006J.json) starts a fresh world with the same founder assignments, seeds, model versions, starting resources, wildlife and 24,000-hour clock as 006I. Relaunch Genesis after the current study has stopped or been paused to load the updated Observer. Select **006J** in Research design. **Match agents** compares founders with 006I at a common saved hour. Discovery, infrastructure and resource feedback change together, so a single comparison cannot isolate their individual effects.

### What residents know

Residents see local conditions and the equipment already present. The initial prompt and action schema omit the research catalogue. Residents can describe an invention using the title, purpose and test plan of a design or the description of an idea. A private English phrase matcher maps supported concepts to simulated effects. It can miss unusual wording or misclassify a proposal. Unsupported ideas remain in the record. The engine does not invent new physics or assign residents a research goal.

A recognized proposal still needs materials, work, validation and production. A resident who produces a new method can teach it or make it again elsewhere. Other residents can operate a completed local facility without learning to build it. Labelling a project as a technology never grants its benefits. Earlier basic skills, including fishing and farming, remain available. Food drying and formal shared storage now require discovery.

### Observer reference

These rules are for the researcher. Residents do not receive this table.

| Discovery | Working effect |
|---|---|
| Rain collection | Each storm hour collects up to two water, to a limit of 36 at a site. Residents can take four at a time. |
| Well | Each site starts with 12 groundwater, capped at 24. Daily recharge is two in heat, six in fair weather and twelve in storms. A withdrawal yields up to four, or six with power. |
| Irrigation | Each new plot at an equipped field gains three yield for the same planting water. Weather can still damage it. |
| Forestry | At an equipped forest, one water plants a plot. Up to four plots can mature at once. After 24 hours each restores up to six wood within the original capacity and reduces land damage by 15 points. |
| Preservation | Protects local food and public stores at the 48-hour spoilage check. Producers retain the original personal preservation benefit. Dry provisions become available with ingredients. |
| Shared stores | Up to 60 units of food, water and wood at a site. Residents can deposit or withdraw three at a time. Membership-based stores can also be organized there. |
| Renewable power | A site gains a charge every four hours up to six. Charges can assist an unfinished test, pump extra water or replace fuel in metal tool production. |
| Freight | A carrier can pack up to eight food, water or wood. Cargo travels with the carrier, remains separate from personal provisions and can be unloaded or handed to a nearby resident. A sea crossing still requires a boat and voyage supplies. Cargo delivery alone is not a sale. |

Harvest pressure accumulates from extraction and planting. Every 24 hours, pressure over eight raises site damage by two points per excess unit up to a daily increase of 25 and a maximum of 80. Other days reduce damage by five points. Damage reduces renewal, habitat capacity and agricultural productivity. Repeated construction does not stack the same facility at one site.

Use **Island Reports → Ecosystem → Land and community projects** for site conditions, builders, construction hours, public stores, recovery and shipments. The Society section retains project stages and personal learning records. Use the Technology timeline to distinguish a proposal from testing, donations, production and use.

## 006K · Resource Choices

The [006K preset](../experiments/studies/006K.json) uses the 006J founders, geography, private invention rules, onshore starting resources, model versions and clock. It changes resource decisions, labels conversation memories and adds coastal observations, offshore fishing and individual family motivations. A comparison with 006J measures these changes together. Select **006K** in Research design after the next Genesis relaunch. Use **Match agents** with an independently started 006J world at an equal saved hour.

- Residents select one named action such as `gather_wood`, `catch_fish`, `hunt_bird`, `collect_sand`, `reap_grain` or `move_to_forest_3720`. Each action specifies its own target. Moving spends a turn without collecting anything.
- The guide distinguishes depleted stocks from missing local sources. Route suggestions describe possible supplies. Personal sightings show where and when a resident last saw supplies, including wildlife and materials. Distant stock changes are hidden.
- The model names its immediate resource in the summary and can put future aims in a separate plan. A conflicting choice can trigger one reconsideration. A remaining mismatch blocks that choice and accompanying speech. The turn is spent and the resident receives feedback. An unavailable supply never yields a different resource. A deliberate sand harvest remains valid.
- Checks use the stated action and summary, including English resource labels and phrasing. A vague summary or synonym can lead to a blocked turn. The simulation cannot infer unspoken intent. No automatic movement or goal is imposed.

Open **Island Reports → Ecosystem → Resource choices** to compare sand actually collected, unavailable actions and blocked mismatches. 006K and 006L block mismatches. The agent timeline shows the explicit selection, review and outcome. Saved events also keep the underlying action and target for comparison with earlier studies. Check successful harvests and remaining needs alongside sand totals, since fewer harvests alone do not imply better decisions.

### Coastal clues and offshore fishing

Only residents on a beach see its coastal clues. Fish appear beyond reach when the offshore population is positive. Thinning shallows reflect a drop since the daily stock check. Birds can disappear over the water at dusk. Each day has a seeded 25% chance of unfamiliar driftwood and a 12% chance of a distant mountain outline in fair weather. Nearby charcoal, brick, glass or dried provision production can cause visible smoke for six hours in fair weather. Wood inscriptions made on a neighboring beach can leave marked scraps 24–35 hours later. These clues never copy inscription text or reveal who lives elsewhere. They set no goal and grant no technology.

Producing water transport unlocks `catch_offshore_fish` at a stocked coast. Each trip occupies one action and ends at the same beach. Crossing to a different island still requires a separate travel decision. A successful trip takes up to three fish plus one for a net or fishing skill and one for practice. The separate offshore stock starts at twice the beach fish capacity. Every 24 hours outside winter it grows by 20% rounded down, at least one, up to capacity. A depleted stock stays empty. Rough seas cost the catch and up to six health, leaving at least one health. The risk is 10% in ordinary weather and 40% during storms. Navigation halves that risk.

**Island Reports → Ecosystem → Coastal clues and offshore fishing** shows current conditions and cumulative trips, catches and injuries at the selected hour. A visible clue alone does not establish that any resident noticed it or inferred a destination. Check the resident’s recorded observation, speech and actions for evidence.

### Remembering speakers in 006K

A remembered message keeps its original sender ID, name, hour and words even if the sender leaves. The prompt also indicates whether that person can be addressed this turn. Conversation and promise records identify listeners separately. Up to two exchanges omitted by local conversation filters can reappear from the resident’s own recent history. These labels reveal no distant locations and grant no remote messaging.

A direct message that explicitly credits someone who has never sent the resident a message can trigger the existing single reconsideration. If the claim persists, the engine withholds the message and records the reason in the agent timeline. For speech accompanying work, the valid work still happens. The engine never redirects a reply. A new conversation about someone else’s suggestion is allowed. The check recognizes common English phrases and skips ambiguous group addresses. It cannot verify paraphrases or reliably distinguish topics when several people have written before.

### Intentions and recorded outcomes in 006K

Residents see their plans separately from the simulation's record of their location, supplies, shelter, last message attempt and four recent work turns. The record uses resolved events. Sending a message leaves physical work outstanding. Failed moves do not change the recorded destination, and a failed harvest cannot add supplies. A short history of resources harvested or given survives when older turns roll off.

The existing reconsideration checks common English claims about arrival, current location, harvests, gifts and shelter construction. It also compares recognized forms of direct address with the selected recipients, including work speech and separate replies. A persistent conflict withholds the message. The simulation never moves anyone or changes a recipient to make a statement true. The Inspector separates the agent summary and recorded result. Delivered conversations exclude withheld messages.

These checks cannot determine intent, verify every quantity, recognize every paraphrase or disambiguate every name. They can also affect deliberate deception. Compare behavior with 006J as a combined change to observation, communication and resource choices.

### Relationships and families in 006K

Each adult sees personal preferences for companionship, independence, children, caregiving and legacy on a 0–100 scale. These reuse the seeded personality and family traits from 006J. Matching founder positions on different islands have equal starting preferences. Loneliness increases the importance of companionship. Immediate danger and existing children can reduce interest in further parenthood. As adults age, passing on knowledge or belongings gains importance. These are influences on deliberation, never assigned goals.

Replies, real assistance, teaching, agreements and gifts can strengthen personal ties. One unanswered message does not earn attachment. Disputes and broken pacts can weaken ties. Nearby dependents and partners stay visible even in crowded locations. Adults can notice when someone close is struggling, including a child running short of supplies. Attachment affects grief when a loss is discovered. Agents see their own feelings, without access to other people's private preference scores.

An adult can invite another to a family pact. The recipient can accept, decline or ignore it. Either partner can leave. Accepting the pact authorizes either eligible adult to choose parenthood while together, but birth requires a separate action. The existing kinship limits, one biological year between births per parent and 150-person world cap still apply. A biological year lasts 120 hours. No pairing, minimum population or births are guaranteed.

Nearby parents continue to provide dependent children with food and water from their own stock. Giving needed provisions can add up to six happiness points depending on caregiving preference. The bonus fades over 24 hours and does not stack. Children can learn from nearby parents, act independently at 18 and inherit under the existing estate rules.

**Island Reports → Generations** shows open family invitations, adult preferences, strongest living attachments, care given, current caregiving bonuses, pacts, births and estates. A strong tie can be a friend or relative. The report distinguishes a preference from an agreement or a birth.

### Sleep, illness and visible distress in 006K

Adults normally sleep eight hours after the hour 17 decision each day. A successful action with `stay_awake=true` defers sleep by four hours. At hour 21 they can defer again. At 100 fatigue, exhaustion forces four hours of sleep. Hunger and thirst continue during sleep. Declining a conversation is separate from physical rest.

Severe hunger, thirst, fatigue or exposure (85 or higher) must persist for more than four consecutive hours before illness increases by one point per hour. Without severe stress, illness falls by one point per waking hour or three per sleeping hour. At 50 illness, health falls by two points per hour. Direct damage from extreme needs still applies. Nearby residents see symptoms and can choose whether to help.

In the 006J hour 53 save, 98 residents had illness at or above 50. Fatigue was the only current severe stressor for 68. A controlled 80-hour comparison with adequate supplies and no voluntary rest ended at zero health under 006J rules and full health after 24 hours of sleep under 006K rules. This isolates sleep and illness effects under those conditions. Other changes in 006K also affect outcomes in the full experiment.

## 006L · Mixed Islands and Mutual Aid

The [006L preset](../experiments/studies/006L.json) starts a separate 200-year world with the same 100 founders, resources, map, sleep rules and model versions as 006K. Use the default world and assignment seeds of 41 to reproduce the comparison. Each island has four Llama, four Qwen, four Ministral, four Munin, two Gemma and two Granite founders. The assignment shuffle leaves Val (a061), Finn (a062) and Gus (a063) on D with Munin. Their starting traits, abilities and supplies are unchanged. Nobody inherits memories from a previous simulation.

In **Island Reports → Quality of Life → Mutual aid**, select an island or the whole world. Counts accumulate by location through the selected checkpoint. Food and water count units given or delivered. A returned gift means a recipient later gave supplies back while gratitude was still active. Trades are separate. Storage counts units deposited or taken. Residents still need to invent and produce a storehouse locally. They can then use the shared stock or establish a voluntary membership charter. Nothing automatically redistributes supplies.

Residents observe symptoms among visible neighbours. Hunger and thirst become visible at 55, tiredness and exposure at 60, weakness at health 65 or illness 15. Personal concern varies with empathy, cooperation, attachment and symptoms. People have no island-wide knowledge of private needs. A resident can send an explicit food or water request or promise. Each promise covers one unit per listener within 24 hours. Repeating a promise does not extend its deadline. Ordinary conversation does not constitute delivery. Departures after a request and missed promises are distinct. Death cancels open requests and promises. Gratitude, guilt and grief affect well-being. Returning help remains a choice.

A death removes that person's practiced skills, unfinished projects and private methods from active use. Taught copies, built structures and records remain. The report records the last living holder of a method at death. Residents learn about deaths through the existing witness and site discovery rules.

Use **Match agents** with independently created 006K and 006L runs at the same saved hour. Both model distribution and social rules change together. A difference cannot be attributed to model mixing alone.

## 006M · Civilizations and Diplomacy

The [006M preset](../experiments/studies/006M.json) retains 006L’s mixed model assignments, 100 founders, 200-year clock, geography, private discovery and mutual aid. Use the default seeds of 41 and compare independently started runs at equal saved hours in **Match agents**. Island origin describes birthplace. Residents can form several communities on one island, move elsewhere, or remain unaffiliated.

### Institutions and culture

Residents name a council using the existing founding action. A second adult must enlist locally to ratify it. The first active council a resident joins represents them until resignation. Personal loyalty reflects belonging, friendships, values and voluntary service. A council can appoint an envoy and propose its own beliefs or customs, replace them, or adopt none. Children at the council seat with a member parent learn stories about customs, alliances, betrayal, exchange, war and peace. Membership is voluntary across generations.

A policy proposal at the seat casts the proposer’s vote. Other members vote there on later turns according to the council’s majority or unanimity rule. At least two members are needed. Ballots expire after 48 hours and close when the electorate or rule changes.

### Diplomacy and resources

Residents discover councils by visiting their seats or meeting their members and can bring those names home. Ordinary personal trade remains available. For collective trade, alliance or peace, the originating council approves terms and its appointed envoy must deliver them at the other seat in the presence of a member. The other council may reject, ignore or approve them. Terms expire after 120 hours. Counteroffers can be made through a separate proposal.

Treaty trade exchanges one carried unit for one available, unreserved unit from the other treasury at its seat. A vote alone never moves resources. Food, wood or water specialization adds up to one unit to a member’s harvest on controlled land, limited by actual stock. Sites cost one wood to claim. Personal disputes and council territory are recorded separately.

### Conflict and evidence

A council may vote to declare war on a known community. Breaking an existing agreement records a betrayal. Guard membership is voluntary. A guard must reach an opposing site and spend one food to press a claim. Travel still requires a vessel and provisions. Local awake volunteers affect the odds. Eligible defensive allies can assist. An undefended capture changes control without injuring anyone. A contested site puts one adult volunteer on each side at risk under the existing injury and death rules. A bilateral peace treaty ends the war. No policy automatically recruits guards, starts an attack or supplies transport.

Open **Island Reports → Civilizations** for active councils, customs, guards, territory, ballots, envoy missions and treaty status. The worldwide history shows the latest 160 events and links to their checkpoints. Island views include events at the location or concerning local councils. Exchange and battle totals count where they happened. Compare proposals, ratifications, deliveries and actual outcomes separately.

### Automatic recovery in 006M

For local runs without a token budget, Genesis retries a failed decision up to twice after the other calls for its model. A truncated reply gets up to 1,024 output tokens and an 8,192-token context on the first retry, then 1,536 and 12,288 if truncated again. The scheduler checks memory before expanding context and uses a smaller admitted window if necessary. Other agents retain their normal limits. Transport failures also qualify after the gateway’s own reconnect attempt.

The journal retains successful replies until the hour commits. If recovery fails, the run stops with the last saved hour intact. Resuming retries missing decisions. Usage records include prior failures and the actual context and output limits.

## 006N · Families and Legacy

Use **New trial → International studies → 006N** or the [saved request](../experiments/studies/006N.json). The 100 founders, six model versions, island assignments, seeds, starting resources, age clock and 150-person living population limit match 006M. Compare the same saved hour in **Match agents**. One biological year takes 120 hours. Neither an invitation nor a birth is guaranteed.

Residents remember the largest crowd they have personally seen at each site. Their latest observation includes the people and children present, and the deaths they have learned of through local evidence. A quieter site may reflect migration. The simulation gives no worldwide census to the agents. Known deaths contribute up to 75 points of concern and a drop from a site's peak contributes up to 25. Seeing children locally reduces that concern by 35 percent.

Interest in having children rises in early adulthood, peaks from 28 through 40 and gradually declines thereafter. This is a simulation setting, with no upper age cutoff for parenthood. Urgent needs reduce interest by 30 percent, compared with 65 percent in 006M. Living children reduce it further. Concern can amplify existing interest and the desire to pass on skills, traditions and knowledge. A zero preference for children remains zero.

Adults can feel one-sided attraction after repeated interactions. Each sees only their own feelings toward up to three eligible nearby adults. A direct message can explicitly invite, accept or decline romance or a family pact, including during reply hours. Ordinary words, group messages, attraction and romance do not authorize parenthood. Family invitations expire after 48 hours. Either adult can leave. A birth still requires a separate parent action with a present eligible partner and is subject to the existing spacing and capacity checks.

**Island Reports → Generations** shows partnerships, open family invitations, pacts, births and the latest individual observations. Check the hour and location on each observation. Someone may have moved since then. Use the comparisons to separate invitations, agreements and actual births.

006N also treats an explicit local model context overflow as a reason to retry the affected decision under the existing bounded memory checks. Other HTTP 400 errors do not trigger larger contexts.
