import IslandReports from './IslandReports'
import WorldViewer from './WorldViewer'
import Island from './Island'
import Archipelago, { type Atlas, type Research } from './Archipelago'
import Comparison from './Comparison'
import Evidence from './Evidence'
import Institutions, {
  type Change,
  type InstitutionsState,
} from './Institutions'
import { useEffect, useId, useState } from 'react'
import {
  ChartColumn,
  ArrowRight,
  BookOpen,
  RefreshCw,
  ScanEye,
  Minus,
  Plus,
  MapPinned,
  Warehouse,
} from 'lucide-react'
import './inspector.css'

type Scores = Record<string, number>
type Bond = { trust: number; affinity: number; last_tick: number }
type Action = {
  title?: string
  pact?: string
  kind?: string
  rule?: string
  action: string
  target?: string | null
  resource?: string | null
  requested?: string | null
  message?: string | null
}
type Episode = Action & {
  tick: number
  location?: string | null
  sender?: string | null
  source: string
  outcome: string
  count: number
}
type Observation = {
  tick: number
  location: string
  stock: Scores
  routes: string[]
}
type Agent = {
  name: string
  age: number
  location: string
  skill: string
  goal: string
  ambition?: string
  background?: string
  values?: string[]
  plan?: string
  frustration?: number
  reflections?: string[]
  inventory: Scores
  needs: Scores
  traits: Scores
  memory?: { observations: Observation[]; episodes: Episode[] }
  bonds?: Record<string, Bond>
  pacts?: Record<string, Record<string, string>>
  invitations?: Record<string, { pact: string; terms: string; tick: number }>
}
type Decision = Change & {
  injury?: number
  product?: string
  barter?: { give: string; want: string }
  harvest?: number
  first_contact?: string[]
  stage?: string
  artifact?: string
  project?: string
  discovered?: string
  invitation?: { pact: string; terms: string }
  birth?: string
  actor: string
  tick: number
  location: string
  proposal: (Action & { summary: string }) | null
  outcome: string
  usage?: {
    model?: string
    choice_review?: { choice: string; summary: string; reason: string }
  }
  other_council?: string
  resource_action?: string
  choice_warning?: string
  speech_withheld?: boolean
  verified_result?: {
    ended_at: string
    moved_from?: string
    message_only?: boolean
    sent_to?: Record<string, string>
    harvested?: Record<string, number>
    gave?: Record<string, string>
  }
  relationship?: { before: string | null; after: string | null }
  exchange?: { resource: string; requested: string }
  source?: string
  trigger?: string
  intent?: string
  audience?: string[]
}
type Agents = Record<string, Agent>
type Run = { id: string; tick: number; name: string }
type Sites = Record<string, { routes: string[]; stock: Scores }>
type Storehouse = {
  founder: string
  proposed_at: number
  built_at: number | null
  members: string[]
  stock: Scores
  materials: Scores
}
export type Snapshot = {
  models?: Record<string, string>
  state: InstitutionsState & {
    atlas?: Atlas
    agents: Agents
    tick: number
    sites?: Sites
    commons?: Record<string, Storehouse>
  }
  events: Decision[]
}

function useRead<T>(url: string, revision: number) {
  const [result, setResult] = useState<{
    url: string
    revision: number
    data?: T
    failed?: boolean
  }>()
  useEffect(() => {
    const controller = new AbortController()
    async function read() {
      try {
        const response = await fetch(url, {
          cache: 'no-store',
          signal: AbortSignal.any([
            controller.signal,
            AbortSignal.timeout(15000),
          ]),
        })
        if (!response.ok) throw new Error()
        const data: T = await response.json()
        if (!controller.signal.aborted) setResult({ url, revision, data })
      } catch {
        if (!controller.signal.aborted)
          setResult({ url, revision, failed: true })
      }
    }
    void read()
    return () => controller.abort()
  }, [url, revision])
  // Retain the last frame during a checkpoint refresh, never across runs.
  return result?.url.split('?')[0] === url.split('?')[0] ? result : undefined
}

function list(values: Scores) {
  return Object.entries(values)
    .map(([key, value]) => key + ' ' + value)
    .join(' · ')
}

function describe(action: Action, agents: Agents) {
  const target =
    action.target &&
    (action.action !== 'move' && Object.hasOwn(agents, action.target)
      ? agents[action.target].name
      : action.target)
  return [
    action.action,
    action.resource,
    action.requested && 'for ' + action.requested,
    target && '→ ' + target,
  ]
    .filter(Boolean)
    .join(' ')
}

function Memory({ agent, agents }: { agent: Agent; agents: Agents }) {
  const observations = agent.memory?.observations ?? []
  const episodes = agent.memory?.episodes ?? []
  return (
    <>
      <h2>Reflections</h2>
      {agent.reflections?.length ? (
        agent.reflections
          .slice()
          .reverse()
          .map((note, i) => (
            <div className="ins-entry" key={i}>
              {note}
            </div>
          ))
      ) : (
        <small>No reflections recorded.</small>
      )}
      <h2>Last observed supplies</h2>
      {observations.length ? (
        observations
          .slice()
          .reverse()
          .map((o) => (
            <div className="ins-entry" key={o.location}>
              <b>
                Hour {o.tick} · {o.location}
              </b>
              <div>{list(o.stock) || 'No supplies recorded'}</div>
              {o.routes.length > 0 && (
                <small>Routes to {o.routes.join(', ')}</small>
              )}
            </div>
          ))
      ) : (
        <small>No observations recorded.</small>
      )}
      <h2>Remembered experiences</h2>
      {episodes.length ? (
        episodes
          .slice()
          .reverse()
          .map((e, i) => (
            <div className="ins-entry" key={i}>
              <small>
                Hour {e.tick} · {e.source}
                {e.sender && ' from ' + (agents[e.sender]?.name || e.sender)}
                {e.location && ' · ' + e.location} · {e.outcome}
                {e.count > 1 && ' · ×' + e.count}
              </small>
              {describe(e, agents)}
              {e.message && <div>“{e.message}”</div>}
            </div>
          ))
      ) : (
        <small>No episodes recorded.</small>
      )}
    </>
  )
}

function Relationships({
  id,
  agents,
  choose,
}: {
  id: string
  agents: Agents
  choose: (peer: string) => void
}) {
  const peers = Object.keys(agents).filter(
    (peer) =>
      peer !== id &&
      (agents[id].bonds?.[peer] ||
        agents[peer].bonds?.[id] ||
        agents[id].pacts?.[peer]),
  )
  if (!peers.length) return <small>No relationships recorded.</small>
  return (
    <>
      <small>
        Each arrow shows one agent’s view of another. Scores range from −100 to
        +100.
      </small>
      {peers.map((peer) => (
        <div key={peer} className="ins-entry">
          <button onClick={() => choose(peer)}>
            Inspect {agents[peer].name}
            <ArrowRight />
          </button>
          {agents[id].pacts?.[peer] ? (
            <small>
              Agreements ·{' '}
              {Object.entries(agents[id].pacts?.[peer] ?? {})
                .map(([kind, terms]) => kind + ' · ' + terms)
                .join(', ')}
            </small>
          ) : null}
          {[
            [id, peer],
            [peer, id],
          ].map(([from, to]) => {
            const bond = agents[from].bonds?.[to]
            if (!bond) return null
            return (
              <div key={from} className="ins-edge">
                <span>
                  {agents[from].name} → {agents[to].name}
                  <small>Hour {bond.last_tick}</small>
                </span>
                {(['trust', 'affinity'] as const).map((metric) => {
                  const value = bond[metric]
                  return (
                    <div key={metric}>
                      {metric} {value > 0 ? '+' : ''}
                      {value}
                      <div className="ins-axis" aria-hidden="true">
                        <span
                          style={{
                            width: Math.abs(value) / 2 + '%',
                            left: 50 + Math.min(value, 0) / 2 + '%',
                            background: value < 0 ? '#f8c77e' : 'var(--mint)',
                          }}
                        />
                      </div>
                    </div>
                  )
                })}
              </div>
            )
          })}
        </div>
      ))}
    </>
  )
}

function History({
  id,
  agents,
  events,
  chat,
}: {
  id: string
  agents: Agents
  events: Decision[]
  chat: boolean
}) {
  const [query, setQuery] = useState('')
  const items = events
    .filter((e) => {
      const p = e.proposal
      if (!chat) return e.actor === id
      if (
        p?.action !== 'say' ||
        e.outcome !== 'accepted' ||
        (e.actor !== id && p.target !== id)
      )
        return false
      return [
        e.actor,
        agents[e.actor]?.name,
        p.target,
        p.target && agents[p.target]?.name,
        p.message,
        e.location,
        'Hour ' + e.tick,
      ]
        .join(' ')
        .toLowerCase()
        .includes(query.toLowerCase().trim())
    })
    .reverse()
  return (
    <>
      {chat && (
        <label>
          Search delivered messages
          <input
            type="search"
            value={query}
            placeholder="Participant, text, place or hour"
            onChange={(e) => setQuery(e.target.value)}
          />
        </label>
      )}
      <small>
        {items.length} {chat ? 'messages' : 'decisions'} in the latest{' '}
        {events.length} run events · newest first
      </small>
      {items.map((e, i) => {
        const p = e.proposal
        return (
          <div className="ins-entry" key={i}>
            <small>
              Hour {e.tick} · {e.location}
              {!chat && ' · ' + e.outcome.replaceAll('_', ' ')}
              {!chat && e.trigger && ' · ' + e.trigger}
              {!chat && e.source && ' · ' + e.source}
              {!chat && e.usage?.model && ' · ' + e.usage.model}
            </small>
            {chat && p?.target ? (
              <b>
                {agents[e.actor]?.name || e.actor} →{' '}
                {agents[p.target]?.name || p.target}
              </b>
            ) : (
              p && (
                <>
                  <b>{describe(p, agents)}</b>
                  <div>
                    {e.verified_result && 'Agent summary · '}
                    <span>{p.summary}</span>
                  </div>
                  {e.verified_result && (
                    <small>
                      Recorded result ·{' '}
                      {e.verified_result.message_only
                        ? e.verified_result.sent_to
                          ? 'Message only to ' +
                            Object.values(e.verified_result.sent_to).join(
                              ', ',
                            ) +
                            ' · '
                          : 'No message delivered · '
                        : ''}
                      {e.verified_result.moved_from &&
                        e.verified_result.moved_from + ' → '}
                      {e.verified_result.ended_at}
                      {Object.entries(e.verified_result.harvested ?? {}).map(
                        ([item, n]) => ' · harvested ' + n + ' ' + item,
                      )}
                      {Object.entries(e.verified_result.gave ?? {}).map(
                        ([item, name]) => ' · gave ' + item + ' to ' + name,
                      )}
                    </small>
                  )}
                  {e.resource_action && (
                    <small>Selected · {e.resource_action}</small>
                  )}
                  {e.usage?.choice_review && (
                    <small>
                      Reconsidered “{e.usage.choice_review.summary}” ·{' '}
                      {e.usage.choice_review.reason}
                    </small>
                  )}
                  {e.choice_warning && (
                    <small>
                      {e.speech_withheld
                        ? 'Message withheld during work'
                        : e.outcome === 'speaker_mismatch' ||
                            e.outcome === 'unverified_claim'
                          ? 'Message withheld'
                          : e.outcome === 'resource_mismatch'
                            ? 'Blocked before execution'
                            : 'Possible mismatch'}{' '}
                      · {e.choice_warning}
                    </small>
                  )}
                  {e.exchange && (
                    <small>
                      Offer of {e.exchange.resource} for {e.exchange.requested}
                    </small>
                  )}
                  {e.relationship && (
                    <small>
                      Relationship changed from{' '}
                      {e.relationship.before || 'unclassified'} to{' '}
                      {e.relationship.after || 'unclassified'}
                    </small>
                  )}
                </>
              )
            )}
            {p?.message && <div>“{p.message}”</div>}
          </div>
        )
      })}
    </>
  )
}

function Profile({
  agent: a,
  model,
  events,
}: {
  agent: Agent
  model?: string
  events: Decision[]
}) {
  return (
    <div className="ins-profile">
      <h3>{a.name}</h3>
      <small>
        Age {a.age} · {a.skill} · {a.location}
      </small>
      {a.background && <p>{a.background}</p>}
      {[
        ['Assigned model', model],
        ['Latest recorded action', events.at(-1)?.proposal?.action],
        [
          'Recent decisions',
          events.length
            ? events.filter((e) => e.outcome === 'accepted').length +
              ' / ' +
              events.length +
              ' accepted'
            : undefined,
        ],
        ['Current goal', a.goal],
        ['Plan', a.plan],
        ['Ambition', a.ambition],
        ['Values', a.values?.join(', ')],
        ['Inventory', list(a.inventory)],
        ['Needs · 100 is urgent', list(a.needs)],
        ['Simulated frustration', a.frustration?.toString()],
        ['Traits', list(a.traits)],
      ].map(
        ([label, value]) =>
          value && (
            <div key={label}>
              <small>{label}</small>
              {value}
            </div>
          ),
      )}
    </div>
  )
}

// A breadth-first layout keeps connected sites near one another. Sites
// have no geographic coordinates, so positions encode no travel distance.
function mapNodes(sites: Sites, agents: Agents) {
  const order: string[] = []
  const columns = Math.ceil(Math.sqrt(Object.keys(sites).length))
  const pending = new Set(Object.keys(sites).sort())
  while (pending.size) {
    const queue = [Array.from(pending)[0]]
    while (queue.length) {
      const key = queue.shift()!
      if (!pending.delete(key)) continue
      order.push(key)
      queue.push(...sites[key].routes)
    }
  }
  const groups = order.map((key) =>
    Object.keys(agents)
      .filter((k) => agents[k].location === key)
      .sort(),
  )
  const heights = groups.map(
    (group) => 94 + 44 * Math.max(1, Math.ceil(group.length / 5)),
  )
  const offsets = [0]
  for (let i = 0; i < order.length; i += columns) {
    offsets.push(
      offsets.at(-1)! + Math.max(...heights.slice(i, i + columns)) + 60,
    )
  }
  const nodes = order.map((name, i) => ({
    name,
    group: groups[i],
    height: heights[i],
    x: 30 + (i % columns) * 324,
    y: 30 + offsets[Math.floor(i / columns)],
  }))
  return { nodes, width: columns * 324, height: offsets.at(-1)! }
}

const lenses = [
  'Individuals',
  'Model groups',
  'Social groups',
  'Economic status',
  'Political affiliations',
  'Relationship network',
]
function layer(snapshot: Snapshot, lens: string) {
  const { agents, organizations = {} } = snapshot.state
  const ids = Object.keys(agents).sort()
  function category(id: string) {
    if (lens === 'Individuals') return id
    if (lens === 'Model groups' || lens === 'Relationship network')
      return snapshot.models?.[id] || 'Unrecorded'
    if (lens === 'Economic status')
      return (
        Object.values(agents[id].inventory).reduce((a, b) => a + b, 0) +
        ' items'
      )
    return (
      Object.entries(organizations)
        .filter(
          ([, o]) =>
            o.members.includes(id) &&
            (lens === 'Political affiliations'
              ? o.kind === 'council'
              : o.kind !== 'council'),
        )
        .map(([key, o]) => o.title + ' (' + key + ')')
        .sort()
        .join(' + ') || 'Unaffiliated'
    )
  }
  const labels = Array.from(new Set(ids.map(category))).sort()
  const color = (label: string) =>
    'hsl(' + ((labels.indexOf(label) * 137 + 160) % 360) + ' 65% 69%)'
  return { category, labels, color }
}

function Network({
  agents,
  choose,
  id,
  colors,
  zoom,
}: {
  agents: Agents
  choose: (key: string) => void
  id: string
  colors: ReturnType<typeof layer>
  zoom: number
}) {
  const keys = Object.keys(agents).sort()
  const size = Math.max(400, Math.ceil(keys.length * 21))
  const nodes = keys.map((key, i) => {
    const angle = (i * 2 * Math.PI) / keys.length - Math.PI / 2
    return {
      key,
      x: size / 2 + Math.cos(angle) * (size / 2 - 40),
      y: size / 2 + Math.sin(angle) * (size / 2 - 40),
    }
  })
  return (
    <svg
      role="group"
      aria-label="Relationship network"
      viewBox={'0 0 ' + size + ' ' + size}
      style={{ width: size * zoom, height: size * zoom }}
    >
      {nodes.flatMap((a, i) =>
        nodes.slice(i + 1).map((b) => {
          const left = agents[a.key].bonds?.[b.key],
            right = agents[b.key].bonds?.[a.key]
          if (!left && !right && !agents[a.key].pacts?.[b.key]) return null
          const selected = [a.key, b.key].includes(id)
          return (
            <line
              key={a.key + b.key}
              x1={a.x}
              x2={b.x}
              y1={a.y}
              y2={b.y}
              stroke={
                (left?.trust ?? 0) + (right?.trust ?? 0) < 0
                  ? '#f8c77e'
                  : 'var(--mint)'
              }
              opacity={selected ? 1 : 0.22}
              strokeWidth={selected ? 2 : 1}
            >
              <title>
                {agents[a.key].name} → {agents[b.key].name} · trust{' '}
                {left?.trust ?? 'unknown'} · reverse {right?.trust ?? 'unknown'}
              </title>
            </line>
          )
        }),
      )}
      {nodes.map(({ key, x, y }) => (
        <g
          key={key}
          className="ins-person"
          tabIndex={0}
          role="button"
          aria-pressed={id === key}
          aria-label={'Trace ' + agents[key].name}
          onClick={() => choose(key)}
          onKeyDown={(e) => {
            if (e.key === 'Enter' || e.key === ' ') {
              e.preventDefault()
              choose(key)
            }
          }}
          transform={'translate(' + x + ' ' + y + ')'}
        >
          <title>
            {agents[key].name} · {colors.category(key)}
          </title>
          <rect
            width={52}
            height={32}
            x={-26}
            y={-16}
            rx={12}
            style={{ fill: colors.color(colors.category(key)) }}
            strokeWidth={id === key ? 5 : 1}
          />
          <text
            textAnchor="middle"
            y={4}
            fontSize={12}
            style={{ fill: '#0b131a' }}
          >
            {agents[key].name.slice(0, 7)}
          </text>
        </g>
      ))}
    </svg>
  )
}

function SiteMap({
  snapshot,
  sites,
  agents,
  id,
  choose,
}: {
  snapshot: Snapshot
  sites: Sites
  agents: Agents
  id: string
  choose: (key: string) => void
}) {
  const [lens, setLens] = useState(lenses[0])
  const colors = layer(snapshot, lens)
  const graph = lens === 'Relationship network'
  const [zoom, setZoom] = useState(1)
  const marker = useId()
  const { nodes, width, height } = mapNodes(sites, agents)
  return (
    <section className="ins-map" aria-label="World map">
      <div className="row">
        <h2>
          <MapPinned />
          {graph ? 'Relationship network' : 'Locations and routes'}
        </h2>
        <div className="actions">
          <button
            aria-label="Zoom out"
            disabled={zoom <= 0.6}
            onClick={() => setZoom(Math.max(0.6, zoom - 0.2))}
          >
            <Minus />
          </button>
          <button aria-label="Reset map zoom" onClick={() => setZoom(1)}>
            {Math.round(zoom * 100)}%
          </button>
          <button
            aria-label="Zoom in"
            disabled={zoom >= 2}
            onClick={() => setZoom(Math.min(2, zoom + 0.2))}
          >
            <Plus />
          </button>
        </div>
      </div>
      <label>
        Color by
        <select value={lens} onChange={(e) => setLens(e.target.value)}>
          {lenses.map((name) => (
            <option key={name}>{name}</option>
          ))}
        </select>
      </label>
      {lens !== 'Individuals' && (
        <small className="ins-legend">
          {colors.labels.map((label) => (
            <span
              key={label}
              style={{ '--swatch': colors.color(label) } as React.CSSProperties}
            >
              {label}
            </span>
          ))}
        </small>
      )}
      <small>
        {graph
          ? 'Nodes show model groups. Select a person to highlight recorded ties. Amber indicates negative combined trust. Use Relationships for directional scores.'
          : 'Select a person to inspect them. Scroll to pan. Arrows show allowed travel.'}
      </small>
      <div
        className="ins-viewport"
        tabIndex={0}
        aria-label={graph ? 'Scrollable network' : 'Scrollable route diagram'}
        role="region"
      >
        {graph ? (
          <Network
            agents={agents}
            choose={choose}
            colors={colors}
            zoom={zoom}
            id={id}
          />
        ) : (
          <svg
            role="group"
            aria-label="Sites, stocks and occupants"
            viewBox={'0 0 ' + width + ' ' + height}
            style={{ width: width * zoom, height: height * zoom }}
          >
            <defs>
              <marker
                id={marker}
                markerWidth="6"
                markerHeight="6"
                refX="5"
                refY="3"
                orient="auto-start-reverse"
              >
                <path d="M0,0 L6,3 L0,6 z" fill="#88b4d3" />
              </marker>
            </defs>
            {nodes.flatMap((a) =>
              sites[a.name].routes.map((name) => {
                const b = nodes.find((node) => node.name === name)!
                const both = sites[b.name].routes.includes(a.name)
                if (both && a.name > b.name) return null
                const x = a.x + 132,
                  y = a.y + a.height / 2,
                  dx = b.x - a.x,
                  dy = b.y + b.height / 2 - y
                const gap = (h: number) =>
                  Math.min(136 / Math.abs(dx), (h / 2 + 4) / Math.abs(dy))
                return (
                  <line
                    key={a.name + '>' + name}
                    x1={x + dx * gap(a.height)}
                    y1={y + dy * gap(a.height)}
                    x2={x + dx * (1 - gap(b.height))}
                    y2={y + dy * (1 - gap(b.height))}
                    stroke="#88b4d3"
                    strokeWidth="2"
                    markerEnd={'url(#' + marker + ')'}
                    markerStart={both ? 'url(#' + marker + ')' : undefined}
                  >
                    <title>
                      {a.name} {both ? '↔' : '→'} {name}
                    </title>
                  </line>
                )
              }),
            )}
            {nodes.map(({ name, group, height, x, y }) => (
              <g
                key={name}
                transform={'translate(' + x + ' ' + y + ')'}
                role="group"
                aria-label={
                  name +
                  ' · routes to ' +
                  (sites[name].routes.join(', ') || 'nowhere')
                }
              >
                <rect
                  width="264"
                  height={height}
                  rx="14"
                  fill="#182838"
                  stroke={group.includes(id) ? 'var(--mint)' : '#3e5a75'}
                />
                <text x="16" y="28" fontWeight="650" fill="#eff7ff">
                  {name}
                </text>
                <text x="16" y="49" fontSize="13" fill="#a8c1d8">
                  {list(sites[name].stock) || 'No supplies recorded'}
                </text>
                <text x="16" y="71" fontSize="12" fill="#a8c1d8">
                  {group.length} present
                </text>
                {group.map((key, i) => (
                  <g
                    key={key}
                    role="button"
                    className="ins-person"
                    tabIndex={0}
                    aria-pressed={id === key}
                    aria-label={'Select ' + agents[key].name + ' at ' + name}
                    transform={
                      'translate(' +
                      (34 + 49 * (i % 5)) +
                      ' ' +
                      (101 + 44 * Math.floor(i / 5)) +
                      ')'
                    }
                    onClick={() => choose(key)}
                    onKeyDown={(e) => {
                      if (e.key === 'Enter' || e.key === ' ') {
                        e.preventDefault()
                        choose(key)
                      }
                    }}
                  >
                    <title>
                      {agents[key].name} · {key} · {colors.category(key)}
                    </title>
                    <rect
                      style={{ fill: colors.color(colors.category(key)) }}
                      strokeWidth={id === key ? 5 : 1}
                      width="44"
                      height="38"
                      x="-22"
                      y="-19"
                      rx="10"
                    />
                    <text
                      style={{ fill: '#0b131a' }}
                      textAnchor="middle"
                      y="4"
                      fontSize="12"
                    >
                      {agents[key].name}
                    </text>
                  </g>
                ))}
              </g>
            ))}
          </svg>
        )}
      </div>
    </section>
  )
}

const warehouseActions = new Map([
  ['propose', 'proposed a storehouse'],
  ['join', 'joined'],
  ['exit', 'left'],
  ['withdraw', 'withdrew'],
  ['deposit', 'deposited'],
])

function LocalStore({ snapshot, id }: { snapshot: Snapshot; id: string }) {
  const { agents, commons, tick } = snapshot.state
  if (!commons) return null
  const location = agents[id].location
  const house = Object.hasOwn(commons, location) ? commons[location] : undefined
  const name = (key: string) => agents[key]?.name || key
  const activity = snapshot.events
    .filter(
      (e) =>
        e.location === location &&
        e.outcome === 'accepted' &&
        e.proposal &&
        warehouseActions.has(e.proposal.action),
    )
    .slice(-5)
    .reverse()
  return (
    <section
      className="ins-store card"
      aria-label={'Storehouse at ' + location}
    >
      <h2>
        <Warehouse />
        Storehouse · {location}
      </h2>
      {!house ? (
        <small>No active storehouse or proposal.</small>
      ) : house.built_at === null ? (
        <>
          <strong className="amber">
            {tick >= house.proposed_at + 48
              ? 'Expired at hour '
              : 'Open until hour '}
            {house.proposed_at + 48}
          </strong>
          <small>
            Proposed by {name(house.founder)} at hour {house.proposed_at}
          </small>
          {tick < house.proposed_at + 48 && (
            <div>
              The proposer pledges 2 wood and the first co-owner pays 1 wood.
              Both adults must be present to build. Later members can join for
              free. Members can deposit or withdraw one unit per action.
            </div>
          )}
        </>
      ) : (
        <>
          <strong className="green">Built at hour {house.built_at}</strong>
          <small>
            Proposed by {name(house.founder)} at hour {house.proposed_at}
          </small>
          <dl>
            <div>
              <dt>Co-owners</dt>
              <dd>{house.members.map(name).join(', ')}</dd>
            </div>
            <div>
              <dt>Shared supplies</dt>
              <dd>{list(house.stock)}</dd>
            </div>
            <div>
              <dt>Construction materials</dt>
              <dd>{list(house.materials)}</dd>
            </div>
          </dl>
          <small>
            Members can deposit or withdraw one unit per action. The last owner
            must empty the storehouse before leaving to recover the building
            materials.
          </small>
        </>
      )}
      {activity.length > 0 && (
        <details>
          <summary>Recent site activity</summary>
          {activity.map((e, index) => (
            <small key={index}>
              Hour {e.tick} · {name(e.actor)}{' '}
              {warehouseActions.get(e.proposal!.action)}
              {e.proposal?.resource && ' ' + e.proposal.resource}
            </small>
          ))}
        </details>
      )}
    </section>
  )
}

function Trial({
  following,
  snapshot,
  run,
  seek,
}: {
  snapshot: Snapshot
  run: string
  seek: (tick: number) => void
  following: boolean
}) {
  const { agents, tick } = snapshot.state
  const ids = Object.keys(agents).sort()
  const [selected, select] = useState(ids[0])
  const id = agents[selected] ? selected : ids[0]
  const [tab, setTab] = useState('Timeline')
  const [watch, setWatch] = useState(() => run === watchRun())
  const [reports, setReports] = useState(false)
  const island =
    Object.keys(snapshot.state.sites ?? {})
      .sort()
      .join(',') === 'beach,fields,forest,spring'
  if (!id) return <small>No agents in this checkpoint.</small>
  return (
    <>
      <label>
        Agent at hour {tick}
        <select value={id} onChange={(e) => select(e.target.value)}>
          {ids.map((k) => (
            <option key={k} value={k}>
              {agents[k].name} · {k}
            </option>
          ))}
        </select>
      </label>
      {snapshot.state.atlas?.homes ? (
        <>
          <div className="world-options">
            <button
              className="watch-toggle"
              aria-pressed={watch}
              onClick={() => setWatch(!watch)}
            >
              <ScanEye />
              {watch ? 'Return to research map' : 'Watch world'}
            </button>
            <button
              className="watch-toggle"
              aria-pressed={reports}
              onClick={() => setReports(!reports)}
            >
              <ChartColumn />
              Island Reports
            </button>
          </div>
          {reports && (
            <IslandReports
              key={run}
              run={run}
              snapshot={snapshot}
              seek={seek}
              choose={select}
            />
          )}
          {watch ? (
            <WorldViewer
              key={following ? 'latest' : tick}
              snapshot={snapshot}
              following={following}
              selected={id}
              choose={select}
            />
          ) : (
            <Global
              snapshot={snapshot}
              run={run}
              seek={seek}
              id={id}
              choose={select}
            />
          )}
        </>
      ) : (
        snapshot.state.sites &&
        Object.keys(snapshot.state.sites).length > 0 && (
          <>
            {island && (
              <button
                className="watch-toggle"
                aria-pressed={watch}
                onClick={() => setWatch(!watch)}
              >
                <ScanEye />
                {watch ? 'Return to site map' : 'Watch island'}
              </button>
            )}
            {island && watch ? (
              <Island
                key={following ? 'latest' : tick}
                snapshot={snapshot}
                run={run}
                following={following}
                selected={id}
                choose={select}
              />
            ) : (
              <SiteMap
                snapshot={snapshot}
                sites={snapshot.state.sites}
                agents={agents}
                id={id}
                choose={select}
              />
            )}
          </>
        )
      )}
      <div className="ins-panels">
        <div>
          <Profile
            agent={agents[id]}
            model={snapshot.models?.[id]}
            events={snapshot.events.filter(
              (e) =>
                e.actor === id &&
                (!e.source || e.source === 'model' || e.source === 'routine'),
            )}
          />
          <LocalStore snapshot={snapshot} id={id} />
        </div>
        <div className="card">
          <div className="tabs">
            {[
              'Timeline',
              'Memory',
              'Relationships',
              'Conversations',
              ...(snapshot.state.organizations || snapshot.state.contracts
                ? ['Institutions']
                : []),
            ].map((name) => (
              <button
                key={name}
                aria-pressed={tab === name}
                onClick={() => setTab(name)}
              >
                {name}
              </button>
            ))}
          </div>
          <div
            className="ins-scroll"
            key={tab + id}
            tabIndex={0}
            role="region"
            aria-label={tab + ' for ' + agents[id].name}
          >
            {tab === 'Institutions' ? (
              <Institutions
                id={id}
                state={snapshot.state}
                events={snapshot.events}
              />
            ) : tab === 'Memory' ? (
              <Memory agents={agents} agent={agents[id]} />
            ) : tab === 'Relationships' ? (
              <Relationships id={id} agents={agents} choose={select} />
            ) : (
              <History
                agents={agents}
                id={id}
                events={snapshot.events}
                chat={tab === 'Conversations'}
              />
            )}
          </div>
        </div>
      </div>
    </>
  )
}

function Global({
  snapshot,
  run,
  seek,
  id,
  choose,
}: {
  snapshot: Snapshot
  run: string
  seek: (n: number) => void
  id: string
  choose: (key: string) => void
}) {
  const [q, search] = useState('')
  const [page, turn] = useState(0)
  const result = useRead<Research>(
    '/api/runs/' +
      encodeURIComponent(run) +
      '/civilizations?end=' +
      snapshot.state.tick +
      '&q=' +
      encodeURIComponent(q) +
      '&page=' +
      page,
    0,
  )
  return (
    <>
      {result?.failed && <small>Could not read civilization evidence.</small>}
      <Archipelago
        atlas={snapshot.state.atlas!}
        agents={snapshot.state.agents}
        sites={snapshot.state.sites!}
        models={snapshot.models ?? {}}
        id={id}
        choose={choose}
        research={result?.data}
        page={page}
        turn={turn}
        search={(value) => {
          turn(0)
          search(value)
        }}
        seek={seek}
      />
    </>
  )
}

function Detail({
  id,
  revision,
  latest,
}: {
  id: string
  revision: number
  latest: number
}) {
  const [at, seek] = useState<number>()

  const result = useRead<Snapshot>(
    '/api/runs/' +
      encodeURIComponent(id) +
      (at === undefined ? '' : '?tick=' + at),
    at === undefined ? revision : 0,
  )
  if (result?.failed)
    return <small>Could not read the checkpoint. Refresh to retry.</small>
  if (!result?.data) return <small>Reading checkpoint…</small>
  return (
    <>
      <Evidence
        sites={Object.keys(result.data.state.sites ?? {})}
        id={id}
        tick={result.data.state.tick}
      />
      {latest > 0 && (
        <div className="row checkpoint">
          <label>
            View checkpoint · {at === undefined ? 'Latest' : 'Hour ' + at}
            <input
              type="range"
              min={0}
              max={latest}
              value={at ?? latest}
              onChange={(e) => seek(+e.target.value)}
            />
          </label>
          <button disabled={at === undefined} onClick={() => seek(undefined)}>
            Follow latest
          </button>
        </div>
      )}
      <Comparison id={id} tick={result.data.state.tick} />
      <Trial
        following={at === undefined}
        snapshot={result.data}
        run={id}
        seek={seek}
      />
    </>
  )
}

function watchRun() {
  return new URLSearchParams(window.location.search).get('watch') ?? ''
}

function Runs() {
  const [revision, refresh] = useState(0)
  const [chosen, select] = useState(watchRun)
  const [live, setLive] = useState(false)
  useEffect(() => {
    let socket: WebSocket
    try {
      socket = new WebSocket(
        (location.protocol === 'https:' ? 'wss://' : 'ws://') +
          location.host +
          '/api/watch',
      )
    } catch {
      return
    }
    let timer: number | undefined
    socket.onopen = () => setLive(true)
    socket.onerror = socket.onclose = () => setLive(false)
    socket.onmessage = (event) => {
      let notice
      try {
        notice = JSON.parse(event.data)
      } catch {
        return
      }
      if (
        typeof notice?.id !== 'string' ||
        !Number.isInteger(notice.tick) ||
        timer !== undefined
      )
        return
      // Coalesce bursts of checkpoint notifications into one pair of reads.
      timer = window.setTimeout(() => {
        timer = undefined
        refresh((value) => value + 1)
      }, 250)
    }
    return () => {
      window.clearTimeout(timer)
      socket.onmessage = socket.onopen = socket.onerror = socket.onclose = null
      socket.close()
    }
  }, [])
  const result = useRead<Run[]>('/api/runs', revision)
  const runs = result?.data ?? []
  const id = runs.find((r) => r.id === chosen)?.id || runs[0]?.id
  useEffect(() => {
    if (id) select(id)
  }, [id])
  return (
    <>
      <div className="row">
        <small>
          Saved checkpoints · read only ·{' '}
          {live ? 'Live updates' : 'Manual refresh'}
        </small>
        <button onClick={() => refresh((value) => value + 1)}>
          <RefreshCw />
          Refresh runs
        </button>
      </div>
      {result?.failed ? (
        <small>Run history unavailable. Check PostgreSQL and refresh.</small>
      ) : !result ? (
        <small>Reading saved runs…</small>
      ) : !id ? (
        <small>No saved runs yet.</small>
      ) : (
        <>
          <label>
            Experiment run
            <select value={id} onChange={(e) => select(e.target.value)}>
              {runs.map((run) => (
                <option key={run.id} value={run.id}>
                  {run.name} · Hour {run.tick} · {run.id}
                </option>
              ))}
            </select>
          </label>
          <Detail
            key={id}
            id={id}
            latest={runs.find((r) => r.id === id)?.tick ?? 0}
            revision={revision}
          />
        </>
      )}
    </>
  )
}

export default function Inspector() {
  const [open, setOpen] = useState(() => Boolean(watchRun()))
  return (
    <section className="inspector card" aria-label="Agent inspector">
      <div className="row">
        <h2>
          <ScanEye />
          Agent inspector
        </h2>
        <button aria-expanded={open} onClick={() => setOpen(!open)}>
          <BookOpen />
          {open ? 'Close inspector' : 'Inspect runs'}
        </button>
      </div>
      {open && <Runs />}
    </section>
  )
}
