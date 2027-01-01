import type { Ecology } from './Ecosystem'
import type { Writing } from './WritingReport'
import type { Generations } from './Generations'
import type { Survival } from './QualityOfLife'
import { useState } from 'react'

type MapOf<T> = Record<string, T>
export type Atlas = {
  continuity?: MapOf<MapOf<number>>
  civic?: import('./Civilizations').Civic
  scarcity?: {
    sites: MapOf<{
      built: MapOf<{ builder: string; hour: number }>
      damage: number
      pressure: number
      water: number
      ground: number
      power: number
      stores: MapOf<number>
      trees: number[]
      totals: MapOf<number>
    }>
    cargo: MapOf<{ origin: string; item: string; units: number }>
  }
  ecology?: Ecology
  writing?: Writing
  learning?: MapOf<{
    practice?: MapOf<number>
    commitments?: {
      hour: number
      speaker: string
      text: string
      intent: string
    }[]
    setbacks?: {
      hour: number
      attempt: (string | null)[]
      result: string
      count: number
    }[]
    projects?: MapOf<{
      function: string
      seen: number
      stage: string
      effort: number
      required: number
    }>
  }>
  agency?: MapOf<{
    motives: MapOf<number>
    goals: { hour: number; goal: string }[]
    regret: number
    fear: number
    grief: number
    memories: {
      hour: number
      name?: string
      cause?: string
      danger?: MapOf<number>
    }[]
    teachings: { from: string; practice?: string; tradition?: string }[]
  }>
  generations?: Generations
  survival?: Survival
  aid?: {
    counts: MapOf<MapOf<number>>
    losses: MapOf<{
      site: string
      skill: string
      last_methods: string[]
      practice: MapOf<number>
    }>
    open: {
      site: string
      kind: string
      donor: string
      recipient: string
      item: string
      due: number
    }[]
  }
  community?: MapOf<{
    loneliness: number
    belonging: number
    curiosity: number
    acquaintances: MapOf<number>
    replies: number
  }>
  rules?: { distance: number; climate: string }
  passages?: MapOf<{ origin: string; destination: string; arrival: number }>
  births?: MapOf<{ hour: number; parents?: string[]; site?: string }>
  homes: MapOf<string>
  coasts: string[]
  origins: MapOf<string>
  visited: MapOf<string[]>
  reports: MapOf<string[]>
  minerals: MapOf<number>
  claims: MapOf<string>
  settlements: MapOf<string>
  disputes?: string[][]
  projects: MapOf<{
    reserved_wood?: number
    wood_donors?: MapOf<number>
    location?: string
    owner: string
    title: string
    stage: string
    function: string
    effort: number
    plan: string
  }>
  artifacts: MapOf<string[]>
  contacts: MapOf<{
    initiator: string
    witness: string
    response?: { hour: number; action: string }
    hour: number
    location: string
  }>
  deaths: MapOf<number>
}
export type Research = {
  rows: MapOf<MapOf<number | string | null>>
  matches?: MapOf<number>
  timeline: MapOf<[number, string, string, string][]>
  routes: [string, string][]
  exchanges: [string, string][]
  migrations: [string, string][]
  conflicts: string[]
}
type Agent = { name: string; location: string; inventory: MapOf<number> }
export function founderModels(
  a: Atlas,
  models: MapOf<string> | undefined,
  group: string,
) {
  const counts = new Map<string, number>()
  for (const [id, g] of Object.entries(a.origins).sort()) {
    const name = models?.[id]
    if (g === group && !a.births?.[id] && name)
      counts.set(name, (counts.get(name) ?? 0) + 1)
  }
  return [...counts]
    .map(([name, n]) => (counts.size > 1 ? n + '× ' + name : name))
    .join(' · ')
}
export const colors = [
  '#69d8c2',
  '#ffbe79',
  '#91b7ff',
  '#e7a8e9',
  '#d9df80',
  '#f99197',
  '#b2a6fb',
  '#94d1fd',
]
export default function Archipelago({
  atlas: a,
  agents,
  models,
  sites,
  choose,
  id,
  research,
  page = 0,
  turn,
  search,
  seek,
}: {
  atlas: Atlas
  agents: MapOf<Agent>
  models: MapOf<string>
  sites: MapOf<{ stock: MapOf<number> }>
  choose: (key: string) => void
  id: string
  research?: Research
  page?: number
  turn?: (n: number) => void
  search: (q: string) => void
  seek: (tick: number) => void
}) {
  const [fog, see] = useState('')
  const [focus, zoom] = useState('')
  const [site, inspect] = useState('')
  const [overlay, show] = useState('Population')
  const groups = Object.keys(a.homes).sort()
  const members = (g: string) =>
    Object.keys(agents).filter((k) => a.origins[k] === g && !(k in a.deaths))
  const visible = new Set(members(fog).flatMap((k) => a.visited[k]))
  const reports = new Set(members(fog).flatMap((k) => a.reports[k] ?? []))
  const present = new Set(members(fog).map((k) => agents[k].location))
  const current = (s: string) => !fog || present.has(s)
  const allowed = (s: string) => !fog || visible.has(s)
  const position = (coast: string) => {
    const angle =
      (2 * Math.PI * a.coasts.indexOf(coast)) / groups.length - Math.PI / 2
    return [450 + 320 * Math.cos(angle), 295 + 195 * Math.sin(angle)]
  }
  const [cx, cy] = position(focus)
  const entries = Object.entries(a.projects)
  return (
    <section className="archipelago">
      <div className="row">
        <h3>Shared world</h3>
        <label>
          Geography
          <select
            value={fog}
            onChange={(e) => {
              inspect('')
              see(e.target.value)
              zoom('')
            }}
          >
            <option value="">Global</option>
            {groups.map((g) => (
              <option key={g} value={g}>
                Observed by {g}
              </option>
            ))}
          </select>
        </label>
        {!fog && (
          <label>
            Overlay
            <select value={overlay} onChange={(e) => show(e.target.value)}>
              {[
                'Population',
                'Model',
                'Inventory',
                'Technology',
                'Contacts',
                'Claims',
                'Knowledge',
                'Minerals',
                'Settlements',
                'Exchanges',
                'Migrations',
                'Conflict sites',
              ].map((o) => (
                <option key={o}>{o}</option>
              ))}
            </select>
          </label>
        )}
        <button onClick={() => zoom('')}>Fit world</button>
      </div>
      <svg
        aria-label="Island map"
        viewBox={
          focus ? [cx - 160, cy - 104, 320, 208].join(' ') : '0 0 900 590'
        }
      >
        {!fog &&
          research &&
          (overlay === 'Exchanges'
            ? research.exchanges
            : overlay === 'Migrations'
              ? research.migrations
              : research.routes
          ).map(([s, t]) => {
            const [x, y] = position(s),
              [u, v] = position(t)
            return (
              <line
                key={s + t}
                x1={x}
                y1={y}
                x2={u}
                y2={v}
                stroke="#8abccc"
                strokeDasharray="5 6"
              />
            )
          })}
        {a.coasts.map((coast) => {
          const [x, y] = position(coast)
          const g = groups.find((key) => a.homes[key] === coast)!
          const color = colors[groups.indexOf(g)]
          const land = Object.keys(sites)
            .filter((s) => s.endsWith(coast.slice(-5)) && allowed(s))
            .sort()
          if (!land.length) return null
          const here = Object.keys(agents).filter(
            (k) =>
              land.includes(agents[k].location) && current(agents[k].location),
          )
          const label = fog
            ? here.length + ' in view'
            : (
                {
                  Exchanges:
                    (research?.exchanges.filter((pair) => pair.includes(coast))
                      .length ?? 0) + ' trade links',
                  Migrations:
                    (research?.migrations.filter((pair) => pair.includes(coast))
                      .length ?? 0) + ' settlement links',
                  'Conflict sites':
                    (research?.conflicts.filter((s) => land.includes(s))
                      .length ?? 0) + ' contested sites',
                  Population: here.length + ' present',
                  Model: founderModels(a, models, g) || 'Unknown',
                  Inventory:
                    here.reduce(
                      (sum, k) =>
                        sum +
                        Object.values(agents[k].inventory).reduce(
                          (v, n) => v + n,
                          0,
                        ),
                      0,
                    ) + ' units',
                  Technology:
                    [
                      ...new Set(here.flatMap((k) => a.artifacts[k] ?? [])),
                    ].join(', ') || 'No artifacts',
                  Contacts:
                    Object.keys(a.contacts)
                      .filter((p) => p.split('-').includes(g))
                      .join(' · ') || 'No contact',
                  Claims:
                    land
                      .map((s) => a.claims[s])
                      .filter(Boolean)
                      .join(', ') || 'Unclaimed',
                  Knowledge:
                    new Set(members(g).flatMap((k) => a.visited[k])).size +
                    ' sites seen',
                  Minerals:
                    land.reduce((v, s) => v + (a.minerals[s] ?? 0), 0) +
                    ' minerals',
                  Settlements:
                    Object.values(a.settlements).filter((s) => land.includes(s))
                      .length + ' homes',
                } as MapOf<string>
              )[overlay]
          return (
            <g
              key={coast}
              transform={'translate(' + x + ' ' + y + ')'}
              onClick={() => zoom(focus === coast ? '' : coast)}
              role="button"
              aria-label={'Island ' + g}
              tabIndex={0}
              onKeyDown={(e) => {
                if (e.key === 'Enter') zoom(coast)
              }}
            >
              <path
                d="M-112 -8 Q-106 -61 -36 -55 Q11 -80 72 -47 Q128 -26 112 19 Q104 64 23 53 Q-24 75 -88 44 Q-121 25 -112 -8Z"
                fill="#193f40"
                stroke={color}
                strokeWidth="2"
              />
              <text y="-73" fill={color} fontWeight="bold">
                {g} · {label.slice(0, 32)}
                <title>{label}</title>
              </text>
              {land.map((s, i) => {
                const people = here.filter((k) => agents[k].location === s)
                return (
                  <g
                    key={s}
                    onClick={(e) => {
                      e.stopPropagation()
                      inspect(s)
                      zoom(coast)
                    }}
                    transform={
                      'translate(' +
                      ((i % 3) - 1) * 67 +
                      ' ' +
                      (i < 3 ? -19 : 17) +
                      ')'
                    }
                  >
                    <title>
                      {s} ·{' '}
                      {!current(s)
                        ? 'Previously visited'
                        : Object.entries(sites[s].stock)
                            .map(([key, n]) => key + ' ' + n)
                            .join(' · ')}
                    </title>
                    <text fontSize="10" fill="#ccddd9">
                      {s.split('_')[0]} {current(s) ? people.length || '' : '·'}
                    </text>
                    {people.map((k, j) => (
                      <circle
                        key={k}
                        cx={((j % 10) - 4.5) * 5.5}
                        cy={7 + Math.floor(j / 10) * 5}
                        r={id === k ? 4 : 2.4}
                        stroke={id === k ? 'white' : 'none'}
                        fill={colors[groups.indexOf(a.origins[k])]}
                        onClick={(e) => {
                          e.stopPropagation()
                          choose(k)
                        }}
                      >
                        <title>
                          {k} · {agents[k].name}
                        </title>
                      </circle>
                    ))}
                  </g>
                )
              })}
            </g>
          )
        })}
      </svg>
      {fog && (
        <p>
          Reported, unvisited sites ·{' '}
          {[...reports].filter((s) => !visible.has(s)).join(', ') || 'None'}
        </p>
      )}
      {site && allowed(site) && !current(site) && (
        <p>{site} · previously visited, current conditions unknown</p>
      )}
      {site && allowed(site) && current(site) && sites[site] && (
        <div>
          <h4>
            {site} ·{' '}
            {Object.values(a.settlements).filter((s) => s === site).length}{' '}
            homes
          </h4>
          <p>
            {Object.entries(sites[site].stock)
              .map(([k, n]) => k + ' ' + n)
              .join(' · ')}
          </p>
          {Object.entries(agents)
            .filter(([, p]) => p.location === site)
            .map(([k, p]) => (
              <button key={k} onClick={() => choose(k)}>
                {p.name} · {k}
              </button>
            ))}
        </div>
      )}
      <small>
        Click an island to zoom or a dot to inspect an agent. Dashed lines show
        completed crossings. Exchanges and migrations link origins for trades
        and foreign settlements. In geographic perspective, dots and stock
        appear only where a living member is present. Evidence below always
        covers the whole world.
      </small>
      {Object.entries(a.contacts).map(([pair, c]) => (
        <p key={pair}>
          {pair} · h{c.hour} · {c.initiator} encountered {c.witness} at{' '}
          {c.location}.{' '}
          {c.response
            ? 'First directed response at h' +
              c.response.hour +
              ' · ' +
              c.response.action
            : 'No directed response recorded.'}
        </p>
      ))}
      <details>
        <summary>Invention history · {entries.length} projects</summary>
        {entries.map(([key, p]) => (
          <p key={key}>
            {key} · {p.owner} · {p.title} · {p.function} · {p.stage} · effort{' '}
            {p.effort}
            <br />
            {p.plan}
          </p>
        ))}
      </details>
      <details open>
        <summary>Civilization comparison</summary>
        <small>
          Counts by founding group. Model comparison measures below the token
          charge are per registered agent, fractions, means or peaks. A dash
          indicates missing evidence.
        </small>
        {research && (
          <div className="arch-table">
            <table>
              <thead>
                <tr>
                  <th>Measure</th>
                  {groups.map((g) => (
                    <th key={g}>{g}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {Object.keys(research.rows[groups[0]] ?? {}).map((key) => (
                  <tr key={key}>
                    <td>{key.replaceAll('_', ' ')}</td>
                    {groups.map((g) => (
                      <td key={g}>{research.rows[g]?.[key] ?? '—'}</td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </details>
      <h3>Historical timelines</h3>
      <form
        className="row"
        onSubmit={(e) => {
          e.preventDefault()
          search(String(new FormData(e.currentTarget).get('q') ?? ''))
        }}
      >
        <input name="q" maxLength={100} placeholder="Action, site or actor" />
        <button>Search history</button>
      </form>
      <small>
        Up to 100 events per origin on each page. Select an event to inspect its
        hour.
      </small>
      {turn && (
        <div className="row">
          <button disabled={!page} onClick={() => turn(page - 1)}>
            Previous events
          </button>
          Page {page + 1}
          <button
            disabled={
              !Object.values(research?.matches ?? {}).some(
                (n) => n > (page + 1) * 100,
              )
            }
            onClick={() => turn(page + 1)}
          >
            Next events
          </button>
        </div>
      )}
      <div className="arch-history">
        {groups.map((g) => (
          <div key={g}>
            <h4>
              Origin {g} · {research?.matches?.[g] ?? 0}
            </h4>
            {research?.timeline[g]?.map(([hour, k, title, site], i) => (
              <button key={i} onClick={() => seek(hour)}>
                h{hour} · {k}
                <br />
                {title}
                <br />
                {site}
              </button>
            ))}
          </div>
        ))}
      </div>
    </section>
  )
}
