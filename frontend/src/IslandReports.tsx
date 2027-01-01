import Civilizations from './Civilizations'
import Ecosystem from './Ecosystem'
import WritingReport from './WritingReport'
import GenerationsReport from './Generations'
import QualityOfLife from './QualityOfLife'
import { useEffect, useMemo, useRef, useState } from 'react'
import {
  Globe2,
  MessagesSquare,
  Users,
  Ship,
  Handshake,
  ChevronRight,
} from 'lucide-react'
import type { Snapshot } from './Inspector'
import { colors, founderModels } from './Archipelago'
import {
  accepted,
  action,
  activity,
  cross,
  daily,
  delivered,
  history,
  islandOf,
  links,
  trade,
  type Event,
  type History,
} from './islandHistory'
import './islandReports.css'

type Props = {
  snapshot: Snapshot
  run: string
  seek: (n: number) => void
  choose: (id: string) => void
}
const tabs = [
  'Overview',
  'Conversations',
  'Society',
  'Civilizations',
  'Writing',
  'Ecosystem',
  'Quality of Life',
  'Generations',
  'Daily reports',
  'Timeline',
]
const plain = (value: string) => value.replaceAll('_', ' ')
const sum = (list: number[]) => list.reduce((x, y) => x + y, 0)
const tally = (items: string[]) => {
  const counts = new Map<string, number>()
  for (const item of items) counts.set(item, (counts.get(item) ?? 0) + 1)
  return (
    Array.from(counts, ([key, n]) => plain(key) + ' × ' + n).join(' · ') ||
    'None'
  )
}

export default function IslandReports({ snapshot, run, seek, choose }: Props) {
  const cache = useRef<History>({ through: 0, events: [] })
  const [loaded, save] = useState<{ snapshot: Snapshot; events: Event[] }>()
  const [error, fail] = useState('')
  const [revision, retry] = useState(0)
  const [scope, select] = useState('')
  const [tab, show] = useState(tabs[0])
  useEffect(() => {
    const controller = new AbortController()
    const { signal } = controller
    fail('')
    history(snapshot, cache.current, async (hour) => {
      const response = await fetch(
        '/api/runs/' + encodeURIComponent(run) + '?tick=' + hour,
        {
          cache: 'no-store',
          signal: AbortSignal.any([signal, AbortSignal.timeout(30000)]),
        },
      )
      if (!response.ok) throw Error('Could not load saved hour ' + hour + '.')
      const part: Snapshot = await response.json()
      if (part.state.tick !== hour) throw Error('Unexpected checkpoint hour.')
      return part.events
    })
      .then((data) => {
        if (signal.aborted) return
        if (data.through >= cache.current.through) cache.current = data
        save({ snapshot, events: data.events })
      })
      .catch((err) => {
        if (!signal.aborted) fail(err.message)
      })
    return () => controller.abort()
  }, [run, snapshot, revision])
  const tick = (loaded?.snapshot ?? snapshot).state.tick
  const atlas = snapshot.state.atlas!
  const groups = Object.keys(atlas.homes).sort()
  return (
    <section className="island-reports" aria-label="Island reports">
      <div className="ir-header">
        <div className="row">
          <h2>
            <Globe2 />
            {scope ? 'Island ' + scope : 'Worldwide'}
          </h2>
          <small>
            {tick !== snapshot.state.tick ? 'Updating · ' : ''}Saved hour {tick}{' '}
            · {tick ? 'Day ' + Math.ceil(tick / 24) : 'Founding'}
          </small>
        </div>
        <div className="ir-scopes">
          {['', ...groups].map((g, i) => (
            <button
              key={g}
              aria-pressed={scope === g}
              onClick={() => select(g)}
            >
              {g && <i style={{ background: colors[i - 1] }} />}
              {g ? 'Island ' + g : 'Worldwide'}
            </button>
          ))}
        </div>
      </div>
      <div className="tabs">
        {tabs
          .filter((t) => t !== 'Civilizations' || atlas.civic)
          .filter((t) => t !== 'Ecosystem' || atlas.ecology)
          .filter((t) => t !== 'Writing' || atlas.writing)
          .filter((t) => t !== 'Generations' || atlas.generations)
          .map((t) => (
            <button key={t} aria-pressed={t === tab} onClick={() => show(t)}>
              {t}
            </button>
          ))}
      </div>
      <div className="ir-content">
        {error ? (
          <div role="alert">
            {error} <button onClick={() => retry(revision + 1)}>Retry</button>
          </div>
        ) : !loaded ? (
          <small>Reading saved events through hour {tick}…</small>
        ) : (
          <Report
            snapshot={loaded.snapshot}
            events={loaded.events}
            scope={scope}
            tab={tab}
            select={select}
            show={show}
            seek={seek}
            choose={choose}
          />
        )}
      </div>
    </section>
  )
}

function Report({
  snapshot,
  events,
  scope,
  tab,
  select,
  show,
  seek,
  choose,
}: Omit<Props, 'run'> & {
  events: Event[]
  scope: string
  tab: string
  select: (g: string) => void
  show: (t: string) => void
}) {
  const { state, models } = snapshot
  const { agents, sites = {}, tick } = state
  const a = state.atlas!
  const groups = Object.keys(a.homes).sort()
  const origin = a.origins
  const island = (s: string) => islandOf(a.homes, s)
  const here = (s: string) => !scope || island(s) === scope
  const place = (s: string) =>
    island(s)
      ? 'Island ' + island(s) + ' · ' + s.split('_')[0]
      : s?.startsWith('sea_')
        ? 'At sea'
        : plain(s || 'Unknown')
  const person = (id: string) =>
    agents[id] ? agents[id].name + ' (' + origin[id] + ' · ' + id + ')' : id
  const locals = useMemo(
    () =>
      scope
        ? events.filter((e) => islandOf(a.homes, e.location) === scope)
        : events,
    [events, scope, a.homes],
  )
  const stats = activity(locals, origin)
  const living = Object.keys(agents).filter((id) => a.deaths[id] === undefined)
  const residents = living.filter((id) => here(agents[id].location))
  const sitesHere = Object.keys(sites).filter((s) => here(s) && island(s))
  const residentsAt = (site: string) =>
    residents.filter((id) => agents[id].location === site)
  const stock = (item: string) =>
    sum(
      sitesHere.map((site) =>
        item === 'mineral'
          ? (a.minerals[site] ?? 0)
          : (sites[site].stock[item] ?? 0),
      ),
    )
  const held = (item: string) =>
    sum(residents.map((id) => agents[id].inventory[item] ?? 0))
  const people = links(snapshot, residents)
  const projects = Object.entries(a.projects).filter(([, p]) =>
    here(p.location ?? agents[p.owner]?.location),
  )
  const homes = Object.entries(a.settlements).filter(([, site]) => here(site))
  const boats = Object.entries(a.passages ?? {}).filter(
    ([, p]) => here(p.origin) || here(p.destination),
  )
  const contacts = Object.entries(a.contacts).filter(([, c]) =>
    here(c.location),
  )
  const orgs = Object.values(state.organizations ?? {}).filter(
    (o) => here(o.location) && o.ratified_at !== null,
  )
  const disputes = (a.disputes ?? []).filter((pair) =>
    pair.some((id) => residents.includes(id)),
  )
  const messages = locals.filter(delivered)
  const summary = (g: string) => {
    const n = living.filter((k) => island(agents[k].location) === g).length
    return {
      g,
      model: founderModels(a, models, g),
      n,
      ...activity(
        events.filter((e) => island(e.location) === g),
        origin,
      ),
    }
  }
  const comparison = tab === 'Overview' && !scope ? groups.map(summary) : []
  const scopeLabel = scope ? 'on island ' + scope : 'worldwide'
  const average = (resource: string) =>
    residents.length
      ? Math.round(
          sum(residents.map((id) => agents[id].needs[resource] ?? 0)) /
            residents.length,
        ) + '/100'
      : '—'
  return (
    <>
      <div className="ir-metrics">
        <div>
          <Users /> {scope ? 'Present' : 'Living'}
          <strong>{residents.length}</strong>
          <small>
            {scope
              ? residents.filter((id) => origin[id] !== scope).length +
                ' visitors'
              : groups.length + ' islands'}
          </small>
        </div>
        <div>
          <MessagesSquare /> Messages<strong>{stats.messages}</strong>
          <small>{stats.speakers} speakers</small>
        </div>
        <div>
          <Handshake /> Trades<strong>{stats.trades}</strong>
          <small>{stats.gifts} gifts</small>
        </div>
        <div>
          <Ship /> Crossings<strong>{stats.arrivals}</strong>
          <small>{boats.length} at sea</small>
        </div>
      </div>
      {tab === 'Civilizations' && a.civic && (
        <Civilizations
          data={a.civic}
          here={here}
          place={place}
          person={person}
          seek={seek}
        />
      )}
      {tab === 'Generations' && a.generations && (
        <GenerationsReport
          snapshot={snapshot}
          scope={scope}
          choose={choose}
          seek={seek}
          person={person}
        />
      )}
      {tab === 'Overview' && (
        <>
          <div className="ir-callout">
            <b>
              {stats.messages
                ? 'Last message at hour ' + stats.last
                : 'No messages delivered yet'}
            </b>
            <span>
              {stats.reciprocal} two-way pairs · {stats.foreign} messages
              between founding groups
            </span>
            <button onClick={() => show('Conversations')}>
              View conversations <ChevronRight />
            </button>
          </div>
          {!scope ? (
            <>
              <h3>Activity by island</h3>
              <small>
                Events count where they happened. Model names identify each
                island’s founding group. Select an island for details.
              </small>
              <div className="ir-scroll">
                <table>
                  <thead>
                    <tr>
                      <th>Island</th>
                      <th>Present</th>
                      <th>Messages</th>
                      <th>Speakers</th>
                      <th>Two-way pairs</th>
                      <th>Last message</th>
                    </tr>
                  </thead>
                  <tbody>
                    {comparison.map(
                      ({
                        g,
                        model,
                        n,
                        messages,
                        speakers,
                        reciprocal,
                        last,
                      }) => (
                        <tr key={g}>
                          <th>
                            <button onClick={() => select(g)}>
                              Island {g}
                              <ChevronRight />
                            </button>
                            <small>{model}</small>
                          </th>
                          <td>{n}</td>
                          <td className={messages ? 'ir-on' : ''}>
                            {messages || 'None'}
                          </td>
                          <td>{speakers}</td>
                          <td>{reciprocal}</td>
                          <td>{last ? 'H' + last : '—'}</td>
                        </tr>
                      ),
                    )}
                  </tbody>
                </table>
              </div>
              <div className="ir-scroll">
                <table>
                  <thead>
                    <tr>
                      <th>Island</th>
                      <th>Food gathered</th>
                      <th>Water</th>
                      <th>Wood</th>
                      <th>Moves</th>
                      <th>Designs</th>
                      <th>Trips out</th>
                      <th>Arrivals¹</th>
                    </tr>
                  </thead>
                  <tbody>
                    {comparison.map((r) => (
                      <tr key={r.g}>
                        <th>Island {r.g}</th>
                        {[
                          r.food,
                          r.water,
                          r.wood,
                          r.moves,
                          r.designs,
                          r.departures,
                          r.arrivals,
                        ].map((v, i) => (
                          <td key={i}>{v}</td>
                        ))}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <small>
                ¹ Landings from other islands. Return trips are excluded.
              </small>
            </>
          ) : (
            <>
              <h3>
                Island {scope} · {summary(scope).model}
              </h3>
              <small>
                Residents and events are grouped by physical location.{' '}
                {
                  living.filter(
                    (id) => origin[id] === scope && !here(agents[id].location),
                  ).length
                }{' '}
                living members of this founding group are away.
              </small>
              {new Set(residents.map((id) => models?.[id]).filter(Boolean))
                .size > 1 && (
                <div className="ir-scroll">
                  <table>
                    <thead>
                      <tr>
                        <th>Resident model</th>
                        <th>Present</th>
                        <th>With goals</th>
                        <th>Messages here</th>
                        <th>To another model</th>
                      </tr>
                    </thead>
                    <tbody>
                      {[
                        ...new Set(
                          residents.map((id) => models?.[id]).filter(Boolean),
                        ),
                      ].map((model) => {
                        const group = residents.filter(
                          (id) => models?.[id] === model,
                        )
                        const sent = messages.filter((e) =>
                          group.includes(e.actor),
                        )
                        return (
                          <tr key={model}>
                            <th>{model}</th>
                            <td>{group.length}</td>
                            <td>
                              {group.filter((id) => agents[id].goal).length}
                            </td>
                            <td>{sent.length}</td>
                            <td>
                              {
                                sent.filter(
                                  (e) =>
                                    e.proposal?.target &&
                                    models?.[e.proposal.target] &&
                                    models[e.proposal.target] !== model,
                                ).length
                              }
                            </td>
                          </tr>
                        )
                      })}
                    </tbody>
                  </table>
                  <small>
                    Current residents and their delivered messages at this
                    island through the selected hour.
                  </small>
                </div>
              )}
              <div className="ir-line">
                Gathered {stats.food} food, {stats.water} water and {stats.wood}{' '}
                wood · {stats.moves} moves · {stats.designs} designs
              </div>
              <div className="ir-scroll">
                <table>
                  <thead>
                    <tr>
                      <th>Location</th>
                      <th>People</th>
                      <th>Food</th>
                      <th>Water</th>
                      <th>Wood</th>
                      <th>Minerals</th>
                    </tr>
                  </thead>
                  <tbody>
                    {sitesHere.sort().map((s) => (
                      <tr key={s}>
                        <th>{s.split('_')[0]}</th>
                        <td>{residentsAt(s).length}</td>
                        {['food', 'water', 'wood'].map((item) => (
                          <td key={item}>{sites[s].stock[item] ?? 0}</td>
                        ))}
                        <td>{a.minerals[s] ?? 0}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </>
          )}
          <div className="ir-grid">
            <article>
              <h3>Resource reserves</h3>
              <table>
                <thead>
                  <tr>
                    <th>Units</th>
                    <th>In nature</th>
                    <th>Carried</th>
                  </tr>
                </thead>
                <tbody>
                  {['food', 'water', 'wood', 'mineral'].map((item) => (
                    <tr key={item}>
                      <th>{item}</th>
                      <td>{stock(item)}</td>
                      <td>{held(item)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </article>
            <article>
              <h3>Living conditions</h3>
              <dl>
                <dt>Mean hunger</dt>
                <dd>{average('food')}</dd>
                <dt>Mean thirst</dt>
                <dd>{average('water')}</dd>
                <dt>Births</dt>
                <dd>{stats.births}</dd>
                <dt>Deaths</dt>
                <dd>{stats.deaths}</dd>
                <dt>Settlements</dt>
                <dd>{homes.length}</dd>
              </dl>
              <small>Higher need scores mean greater urgency.</small>
            </article>
          </div>
          <h3>Sea travel and first contact</h3>
          <small>
            {stats.departures} departures · {stats.arrivals} landings from other
            islands · {stats.landings - stats.arrivals} returns ·{' '}
            {contacts.length} first contacts
          </small>
          {boats.map(([id, p]) => (
            <div className="ir-line" key={id}>
              {person(id)} · {place(p.origin)} → {place(p.destination)} · due H
              {p.arrival}
            </div>
          ))}
          {contacts.map(([pair, c]) => (
            <div className="ir-line" key={pair}>
              H{c.hour} · {person(c.initiator)} met {person(c.witness)} at{' '}
              {place(c.location)}
              {c.response &&
                ' · ' + plain(c.response.action) + ' at H' + c.response.hour}
            </div>
          ))}
        </>
      )}
      {tab === 'Conversations' && (
        <>
          <h3>Who is talking {scopeLabel}?</h3>
          <small>
            {stats.pairs} distinct pairs · {stats.reciprocal} spoke both ways ·{' '}
            {stats.foreign} messages between founding groups. Only delivered
            speech counts. Letters identify the speakers’ origins.
            {messages.some((e) => e.audience) &&
              ' Group speech counts once per listener. Each row shows one delivery.'}
            {messages.some((e) => e.intent) &&
              (a.continuity
                ? ' Direct family and romance invitations can be answered in conversation. See Generations for agreements.'
                : ' Intent labels describe what the speaker said. Trades and pacts require separate actions.')}
          </small>
          {messages.length > 0 && (
            <div className="ir-scroll">
              <table>
                <thead>
                  <tr>
                    <th>From ↓ / To →</th>
                    {groups.map((g) => (
                      <th key={g}>{g}</th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {groups.map((g) => (
                    <tr key={g}>
                      <th>Group {g}</th>
                      {groups.map((h) => {
                        const count = messages.filter(
                          (m) =>
                            origin[m.actor] === g &&
                            origin[m.proposal!.target!] === h,
                        ).length
                        return (
                          <td className={count ? 'ir-on' : ''} key={h}>
                            {count}
                          </td>
                        )
                      })}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
          <Log
            key={scope}
            rows={messages}
            chat
            origin={origin}
            place={place}
            person={person}
            seek={seek}
          />
        </>
      )}
      {tab === 'Quality of Life' && (
        <QualityOfLife
          snapshot={snapshot}
          scope={scope}
          events={locals}
          choose={choose}
          seek={seek}
          person={person}
        />
      )}
      {tab === 'Ecosystem' && a.ecology && (
        <Ecosystem
          snapshot={snapshot}
          scope={scope}
          events={locals}
          seek={seek}
          person={person}
          place={place}
        />
      )}
      {tab === 'Writing' && a.writing && (
        <WritingReport
          key={scope + ':' + tick}
          data={a.writing}
          homes={a.homes}
          scope={scope}
          person={person}
          place={place}
          seek={seek}
        />
      )}
      {tab === 'Society' && (
        <>
          {a.agency && (
            <>
              <h3>Personal goals and experience</h3>
              <small>
                Residents set their own goals. Open a name to see recent
                changes, memories and family teachings. Motivation scores show
                individual preferences out of 100.
              </small>
              {residents.map((id) => {
                const life = a.agency![id]
                const learned = a.learning?.[id]
                return (
                  <details key={id}>
                    <summary>
                      {person(id)} · {agents[id].goal || 'No current goal'}
                    </summary>
                    <div className="ir-line">
                      Fear {life.fear} · Grief {life.grief} · Regret{' '}
                      {life.regret}
                    </div>
                    <div className="ir-line">
                      {Object.entries(life.motives)
                        .map(([label, value]) => plain(label) + ' ' + value)
                        .join(' · ')}
                    </div>
                    {a.learning && (
                      <>
                        <div className="ir-line">
                          Plan · {agents[id].plan || 'No plan recorded'}
                        </div>
                        {Object.entries(learned?.practice ?? {}).map(
                          ([task, level]) => (
                            <div key={task}>
                              Practice · {plain(task)} · {level}/3
                            </div>
                          ),
                        )}
                        {learned?.setbacks?.map((n, i) => (
                          <div key={'setback' + i}>
                            Hour {n.hour} ·{' '}
                            {plain(n.attempt.filter(Boolean).join(' '))} ·{' '}
                            {plain(n.result)} × {n.count}
                          </div>
                        ))}
                        {learned?.commitments?.map((n, i) => (
                          <div key={'promise' + i}>
                            Hour {n.hour} · {person(n.speaker)} · {n.intent} ·{' '}
                            {n.text}
                          </div>
                        ))}
                        {Object.entries(learned?.projects ?? {}).map(
                          ([key, project]) => (
                            <div key={key}>
                              Last seen at hour {project.seen} ·{' '}
                              {project.function} ({key}) · {project.stage} ·
                              effort {project.effort}/{project.required}
                            </div>
                          ),
                        )}
                      </>
                    )}
                    {life.goals.map((g, i) => (
                      <div key={'goal' + i}>
                        Hour {g.hour} · {g.goal || 'Dropped previous goal'}
                      </div>
                    ))}
                    {life.memories.map((m, i) => (
                      <div key={'memory' + i}>
                        Hour {m.hour} ·{' '}
                        {m.name
                          ? 'Learned of ' +
                            m.name +
                            '’s death (' +
                            m.cause +
                            ')'
                          : 'Danger from ' +
                            Object.keys(m.danger ?? {}).join(', ')}
                      </div>
                    ))}
                    {life.teachings.map((lesson, i) => (
                      <div key={'lesson' + i}>
                        Learned from {person(lesson.from)} ·{' '}
                        {lesson.practice ?? lesson.tradition}
                      </div>
                    ))}
                  </details>
                )
              })}
            </>
          )}
          {a.community && residents.length > 0 && (
            <>
              <h3>Social needs</h3>
              <small>
                Resident averages out of 100 at hour {tick}. High loneliness
                means more need for contact. High curiosity means more interest
                in discovery.
              </small>
              <div className="ir-line">
                {(['loneliness', 'belonging', 'curiosity'] as const)
                  .map(
                    (key) =>
                      plain(key) +
                      ' ' +
                      Math.round(
                        sum(residents.map((id) => a.community![id][key])) /
                          residents.length,
                      ),
                  )
                  .join(' · ')}
              </div>
              <details>
                <summary>Individual needs and acquaintances</summary>
                {residents.map((id) => {
                  const life = a.community![id]
                  return (
                    <div key={id} className="ir-line">
                      {person(id)} · loneliness {life.loneliness} · belonging{' '}
                      {life.belonging} · curiosity {life.curiosity} ·{' '}
                      {Object.keys(life.acquaintances).length} acquaintances ·{' '}
                      {life.replies} reply opportunities
                    </div>
                  )
                })}
              </details>
            </>
          )}
          <h3>Relationships and diplomacy</h3>
          <small>
            Current ties involving at least one resident. Friendship and rivalry
            use mutual trust and affinity scores. Each pair counts once per
            type.
          </small>
          <div className="ir-line">{tally(people.map((p) => p.type))}</div>
          <small>
            {people.filter((p) => origin[p.left] !== origin[p.right]).length}{' '}
            ties between founding groups · {stats.agreements} agreements reached
          </small>
          {people.length > 0 && (
            <details>
              <summary>See all ties</summary>
              {people.map((p) => (
                <div className="ir-line" key={p.left + p.right + p.type}>
                  {person(p.left)} ↔ {person(p.right)} · {plain(p.type)}{' '}
                  {p.terms}
                </div>
              ))}
            </details>
          )}
          <h3>Trade and conflict</h3>
          <div className="ir-line">
            {stats.trades} completed trades ·{' '}
            {
              locals.filter((e) => accepted(e) && trade(e) && cross(e, origin))
                .length
            }{' '}
            between groups · {stats.conflicts} disputes or contests initiated ·{' '}
            {disputes.length} open disputes
          </div>
          {disputes.map((pair) => (
            <div key={pair.join('-')}>{pair.map(person).join(' ↔ ')}</div>
          ))}
          <h3>Leadership and settlements</h3>
          {!orgs.length && <small>No ratified organizations recorded.</small>}
          {orgs.map((o, i) => (
            <div className="ir-line" key={i}>
              {o.title} · {o.kind} ·{' '}
              {o.leader ? 'Led by ' + person(o.leader) : 'No leader'} ·{' '}
              {o.members.length} members
            </div>
          ))}
          <small>{homes.length} recorded settlements</small>
          {homes.map(([id, site]) => (
            <div className="ir-line" key={id}>
              {person(id)} · {place(site)}
            </div>
          ))}
          <h3>Technology and inventions</h3>
          <small>Artifacts held by current residents</small>
          <div className="ir-line">
            {tally(residents.flatMap((id) => a.artifacts[id] ?? []))}
          </div>
          <small>
            {projects.length} projects started here · {stats.validated}{' '}
            validations
          </small>
          {projects.map(([key, p]) => (
            <details key={key}>
              <summary>
                {p.title} · {p.stage}
              </summary>
              {person(p.owner)} · {p.function} · effort {p.effort}
              {p.wood_donors && (
                <div>
                  Wood donated by{' '}
                  {Object.entries(p.wood_donors)
                    .map(([id, n]) => person(id) + ' × ' + n)
                    .join(', ')}{' '}
                  · {p.reserved_wood ?? 0} left
                </div>
              )}
              <br />
              {p.plan}
            </details>
          ))}
          <h3>Population directory</h3>
          <small>
            Choose a person to update the agent profile below the map.
          </small>
          <div className="ir-directory">
            {residents.map((id) => (
              <button key={id} onClick={() => choose(id)}>
                {person(id)} · {agents[id].age}y · {place(agents[id].location)}
              </button>
            ))}
          </div>
        </>
      )}
      {tab === 'Daily reports' && (
        <Days rows={locals} tick={tick} origin={origin} seek={seek} />
      )}
      {tab === 'Timeline' && (
        <Log
          key={scope}
          rows={locals}
          origin={origin}
          place={place}
          person={person}
          seek={seek}
        />
      )}
    </>
  )
}

function Days({
  rows,
  tick,
  origin,
  seek,
}: {
  rows: Event[]
  tick: number
  origin: Record<string, string>
  seek: (n: number) => void
}) {
  const days = daily(rows, tick, origin)
  const metrics = {
    messages: 'Messages',
    speakers: 'Speakers',
    moves: 'Moves',
    food: 'Food gathered',
    wood: 'Wood gathered',
    water: 'Water gathered',
    designs: 'Designs',
    settlements: 'New settlements',
    trades: 'Trades',
    departures: 'Departures',
    arrivals: 'Crossings',
    contacts: 'First contacts',
    conflicts: 'Disputes and contests',
  }
  const [metric, setMetric] = useState<keyof typeof metrics>('messages')
  const max = days.reduce((n, d) => Math.max(n, d[metric]), 1)
  if (!days.length)
    return <small>The first summary will appear after hour 1.</small>
  return (
    <>
      <div className="row">
        <h3>Development by day</h3>
        <select
          aria-label="Daily measure"
          value={metric}
          onChange={(e) => setMetric(e.target.value as keyof typeof metrics)}
        >
          {Object.entries(metrics).map(([k, v]) => (
            <option value={k} key={k}>
              {v}
            </option>
          ))}
        </select>
      </div>
      <small>
        Each day covers 24 simulated hours. Select a day to inspect its last
        saved hour.
      </small>
      <div className="ir-bars">
        {days.map((d) => (
          <button key={d.day} onClick={() => seek(d.end)}>
            <span>
              Day {d.day}
              {d.end % 24 ? '*' : ''}
            </span>
            <span>
              <i style={{ width: (d[metric] / max) * 100 + '%' }} />
            </span>
            <b>{d[metric]}</b>
          </button>
        ))}
      </div>
      {tick % 24 !== 0 && <small>* Day in progress</small>}
      <h3>Daily summaries</h3>
      <small>
        Generated from saved events. Days with no recorded actions are included.
      </small>
      {days.reverse().map((d) => (
        <article key={d.day} className="ir-day">
          <div className="row">
            <b>
              Day {d.day}
              {d.end % 24 ? ' · In progress' : ''}
            </b>
            <small>
              H{(d.day - 1) * 24 + 1} – H{d.end}
            </small>
          </div>
          {d.total ? (
            <>
              <p>
                {d.speakers
                  ? d.speakers +
                    ' speakers sent ' +
                    d.messages +
                    ' messages. ' +
                    d.reciprocal +
                    ' pairs spoke both ways. ' +
                    d.foreign +
                    ' messages crossed founding groups.'
                  : 'No delivered messages.'}{' '}
                Agents made {d.moves} moves and gathered {d.food} food,{' '}
                {d.water} water and {d.wood} wood.
              </p>
              <small>
                {d.designs} designs · {d.validated} validations · {d.trades}{' '}
                trades · {d.agreements} agreements · {d.conflicts} disputes or
                contests · {d.departures} departures · {d.arrivals} crossings ·{' '}
                {d.contacts} first contacts · {d.settlements} new settlements ·{' '}
                {d.births} births · {d.deaths} deaths
              </small>
            </>
          ) : (
            <p>No accepted actions recorded.</p>
          )}
        </article>
      ))}
    </>
  )
}

function Log({
  rows,
  chat = false,
  origin,
  place,
  person,
  seek,
}: {
  rows: Event[]
  chat?: boolean
  origin: Record<string, string>
  place: (s: string) => string
  person: (id: string) => string
  seek: (n: number) => void
}) {
  const [query, search] = useState('')
  const [filter, setFilter] = useState('')
  const [page, setPage] = useState(0)
  const [ascending, order] = useState(false)
  const [pair, setPair] = useState('')
  const pairKey = (e: Event) => [e.actor, e.proposal?.target].sort().join('/')
  const threads = chat ? [...new Set(rows.map(pairKey))].sort() : []
  const options = chat
    ? ['Between groups', 'Within group']
    : [
        'Milestones',
        'Speech',
        'Travel',
        'Technology',
        'Trade',
        'Diplomacy',
        'Conflicts',
        'Unaccepted',
      ]
  function include(e: Event) {
    const verb = action(e)
    switch (filter) {
      case 'Between groups':
        return cross(e, origin)
      case 'Within group':
        return !cross(e, origin)
      case 'Milestones':
        return !!(
          e.first_contact?.length ||
          e.birth ||
          e.artifact ||
          e.stage ||
          e.discovered ||
          e.relationship ||
          [
            'death',
            'arrival',
            'travel',
            'settle',
            'agree',
            'contest',
            'dispute',
            'found',
            'motion',
          ].includes(verb)
        )
      case 'Speech':
        return delivered(e)
      case 'Travel':
        return ['travel', 'arrival', 'settle'].includes(verb)
      case 'Technology':
        return [
          'design',
          'idea',
          'revise',
          'test',
          'assist',
          'supply',
          'use',
          'produce',
          'teach',
          'offer_method',
          'buy_method',
          'abandon',
        ].includes(verb)
      case 'Trade':
        return (
          trade(e) ||
          ['offer', 'give', 'decline', 'list_goods', 'vend', 'lend'].includes(
            verb,
          )
        )
      case 'Diplomacy':
        return (
          e.first_contact?.length ||
          ['invite', 'agree', 'refuse', 'leave_pact', 'share_map'].includes(
            verb,
          )
        )
      case 'Conflicts':
        return (
          ['dispute', 'contest', 'yield_claim'].includes(verb) ||
          e.relationship?.after === 'rivalry'
        )
      default:
        return true
    }
  }
  function describe(e: Event) {
    const p = e.proposal
    const target = p?.target
    const recipient =
      e.other_council ||
      (target &&
        (origin[target]
          ? person(target)
          : target.includes('_')
            ? place(target)
            : target))
    const item = e.exchange ?? p
    return [
      person(e.actor),
      !chat && plain(action(e)),
      recipient && (action(e) === 'arrival' ? 'from ' : '→ ') + recipient,
      e.audience &&
        '· group with ' +
          e.audience
            .filter((k) => k !== target)
            .map(person)
            .join(', '),
      e.intent && e.trigger === 'reply' && '· reply',
      e.intent && e.intent !== 'chat' && '· ' + e.intent,
      item?.resource,
      item?.requested && 'for ' + item.requested,
      p?.title,
      p?.pact,
      p?.rule,
      e.invitation?.pact,
      e.invitation?.terms,
      e.artifact,
      e.stage,
      e.relationship?.after,
      e.birth && 'birth ' + person(e.birth),
      e.first_contact?.length && 'first contact ' + e.first_contact.join(', '),
    ]
      .filter(Boolean)
      .join(' ')
  }
  const hits = rows.filter((e) => {
    if (
      filter === 'Unaccepted'
        ? accepted(e) || e.outcome === 'applied'
        : !accepted(e) && e.outcome !== 'applied'
    )
      return false
    if (!include(e) || (chat && pair && pairKey(e) !== pair)) return false
    return (
      !query.trim() ||
      [
        describe(e),
        place(e.location),
        e.location,
        'H' + e.tick,
        e.proposal?.message,
        e.outcome,
      ]
        .join(' ')
        .toLowerCase()
        .includes(query.trim().toLowerCase())
    )
  })
  if (!ascending) hits.reverse()
  const last = Math.max(0, Math.ceil(hits.length / 30) - 1),
    current = Math.min(page, last)
  return (
    <>
      {!chat && <h3>Event history</h3>}
      <div className="ir-filters">
        {threads.length > 0 && (
          <select
            aria-label="Conversation pair"
            value={pair}
            onChange={(e) => {
              setPair(e.target.value)
              setPage(0)
            }}
          >
            <option value="">All pairs</option>
            {threads.map((key) => (
              <option key={key} value={key}>
                {key.split('/').map(person).join(' ↔ ')}
              </option>
            ))}
          </select>
        )}
        <input
          type="search"
          aria-label="Search report"
          placeholder="Name, ID, action, place or text"
          value={query}
          onChange={(e) => {
            search(e.target.value)
            setPage(0)
          }}
        />
        <select
          aria-label="Report filter"
          value={filter}
          onChange={(e) => {
            setFilter(e.target.value)
            setPage(0)
          }}
        >
          <option value="">{chat ? 'All messages' : 'Recorded actions'}</option>
          {options.map((o) => (
            <option key={o}>{o}</option>
          ))}
        </select>
        <button
          onClick={() => {
            order(!ascending)
            setPage(0)
          }}
        >
          {ascending ? 'Oldest first' : 'Newest first'}
        </button>
      </div>
      <small>
        {hits.length} {chat ? 'delivered messages' : 'events'} · Select an hour
        to inspect its checkpoint.
      </small>
      {!hits.length && (
        <div className="ir-line">
          {chat && !rows.length
            ? 'No messages delivered here yet.'
            : 'No matching events.'}
        </div>
      )}
      {hits.length > 30 && (
        <div className="row">
          <button disabled={!current} onClick={() => setPage(current - 1)}>
            Previous
          </button>
          Page {current + 1} of {last + 1}
          <button
            disabled={current === last}
            onClick={() => setPage(current + 1)}
          >
            Next
          </button>
        </div>
      )}
      <div
        className="ir-feed"
        key={current + query + filter + pair + ascending}
      >
        {hits.slice(current * 30, current * 30 + 30).map((e, i) => (
          <div className="ir-line" key={i}>
            <div className="row">
              <strong>{describe(e)}</strong>
              <button onClick={() => seek(e.tick)}>
                H{e.tick} · {place(e.location)}
              </button>
            </div>
            {delivered(e) && <blockquote>“{e.proposal?.message}”</blockquote>}
            {!accepted(e) && <small>{plain(e.outcome)}</small>}
          </div>
        ))}
      </div>
    </>
  )
}
