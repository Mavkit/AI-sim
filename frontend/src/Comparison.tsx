import { useEffect, useState } from 'react'
import { ChartNoAxesCombined, Download } from 'lucide-react'
import './comparison.css'
import Matched from './Matched'
import Validation from './Validation'

type Metrics = Record<string, number | null>
type Data = {
  study?: string
  id: string
  readonly: boolean
  start: number
  end: number
  elapsed_seconds: number
  inventory_friends_pearson: number | null
  facets: Record<string, string[]>
  groups: { model: string; n: number; metrics: Metrics }[]
  people: {
    actor: string
    name: string
    model: string
    inventory: number
    accepted: number
    decisions: number
    friends: number
    offices: number
  }[]
}

type Report = {
  model: string
  groups: Record<string, string>
  prompt_version?: string
  observed: Metrics
  notes: { category: string; text: string; citations: string[] }[]
}

const panels: Record<string, string[]> = {
  Economy: [
    'inventory',
    'median_inventory',
    'inventory_change',
    'inventory_gini',
    'trades',
    'paid_jobs',
    'properties',
    'enterprises',
  ],
  Social: [
    'friends',
    'romance',
    'marriage',
    'family',
    'alliance',
    'truce',
    'belief',
    'tradition',
    'currency',
    'degree_fraction',
    'trust_given',
    'trust_received',
    'cooperation',
    'cooperation_fraction',
    'rivalry_starts',
    'rivalry_ends',
    'memberships',
  ],
  Governance: [
    'offices',
    'elections_won',
    'proposals',
    'ratifications',
    'votes',
    'motions_passed',
    'decisive_votes',
  ],
  Decisions: [
    'decisions',
    'accepted',
    'rejected',
    'repeat_rejections',
    'acceptance_fraction',
    'plans',
    'reflections',
  ],
  Benchmarks: [
    'probe_goals',
    'probe_planning',
    'probe_memory',
    'probe_negotiation',
    'probe_recovery',
    'probe_personality',
    'probe_social',
  ],
  Inference: [
    'model_calls',
    'failures',
    'latency_ms',
    'output_tokens',
    'output_tokens_per_call',
    'cold_fraction',
    'peak_memory_mib',
    'peak_swap_used_mib',
    'decisions_per_wall_second',
  ],
}
const labels: Record<string, string> = {
  inventory: 'Personal items',
  median_inventory: 'Median items',
  inventory_change: 'Net items',
  inventory_gini: 'Inventory Gini',
  enterprises: 'Enterprises founded',
  properties: 'Storehouse shares',
  ratifications: 'Institutions founded',
  trust_received: 'Trust received',
  degree_fraction: 'Network degree',
  latency_ms: 'Latency (ms)',
  peak_memory_mib: 'Peak model MiB',
  peak_swap_used_mib: 'Peak host swap MiB',
  decisions_per_wall_second: 'Decisions / s',
  cold_fraction: 'Cold call share',
  repeat_rejections: 'Repeated rejections',
}

function Export({ value, title }: { value: object; title: string }) {
  return (
    <a
      href={
        'data:application/json;charset=utf-8,' +
        encodeURIComponent(JSON.stringify(value, null, 2))
      }
      download={title + '.json'}
    >
      <Download />
      {title} JSON
    </a>
  )
}

function Observer({ data }: { data: Data }) {
  const [model, setModel] = useState('gpt-oss:20b')
  const [result, setResult] = useState<Report>()
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  async function request(generate: boolean) {
    setBusy(true)
    setError('')
    setResult(undefined)
    const { start, end } = data
    try {
      const path = '/api/runs/' + encodeURIComponent(data.id) + '/observer'
      const response = generate
        ? await fetch(path, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json', 'X-Genesis': '1' },
            body: JSON.stringify({ start, end, model }),
          })
        : await fetch(path + '?start=' + start + '&end=' + end)
      if (!response.ok) {
        const message = (await response.json()).detail
        setError(
          typeof message === 'string' ? message : 'Check the model and period.',
        )
      } else setResult(await response.json())
    } catch {
      setError('Observer unavailable. Check the local service.')
    } finally {
      setBusy(false)
    }
  }
  return (
    <details className="cmp-report">
      <summary>
        Research observer · hours {data.start + 1}–{data.end}
      </summary>
      <small>
        All groups in this period, regardless of table filters. Scheduled
        reports cover completed days and the entire finished trial. New reports
        calculate observations directly and use local inference for follow-up
        questions.
      </small>
      <div className="cmp-controls">
        <button disabled={busy} onClick={() => request(false)}>
          Read scheduled report
        </button>
        {!data.readonly && (
          <>
            <label>
              Benchmarked local model
              <input value={model} onChange={(e) => setModel(e.target.value)} />
            </label>
            <button
              disabled={busy || !model.trim()}
              onClick={() => request(true)}
            >
              Generate locally
            </button>
          </>
        )}
      </div>
      {busy && <small role="status">Reading evidence…</small>}
      {error && <small role="alert">{error}</small>}
      {result && (
        <>
          <div className="row">
            <strong>{result.model}</strong>
            <Export value={result} title="Report" />
          </div>
          <small>
            {Object.entries(result.groups)
              .map(([key, name]) => key + ' = ' + name)
              .join(' · ')}
          </small>
          {result.prompt_version !== 'observer-v2' && (
            <small role="alert">
              Legacy model commentary can misread the cited values. Verify each
              statement against the recorded metrics.
            </small>
          )}
          {result.notes.map((note, i) => (
            <div className="ins-entry" key={i}>
              <h2>{note.category}</h2>
              {note.text}
              <small>
                Recorded metrics ·{' '}
                {note.citations
                  .map((c) => c + ' = ' + result.observed[c])
                  .join(' · ')}
              </small>
            </div>
          ))}
        </>
      )}
    </details>
  )
}

function Panel({ id, tick }: { id: string; tick: number }) {
  const [filters, filter] = useState<Record<string, string>>({})
  const [fixedStart, from] = useState<number>()
  const start = fixedStart ?? Math.max(0, tick - 24)
  const [panel, select] = useState('Economy')
  const [data, setData] = useState<Data>()
  const [failed, fail] = useState(false)
  const [measured, mark] = useState('')
  const query = new URLSearchParams({
    ...filters,
    start: String(Math.min(start, tick)),
    end: String(tick),
  }).toString()
  useEffect(() => {
    const controller = new AbortController()
    fail(false)
    const url = '/api/runs/' + encodeURIComponent(id) + '/comparison?' + query
    fetch(url, { signal: controller.signal, cache: 'no-store' })
      .then(async (response) => {
        if (!response.ok) throw Error()
        const next = await response.json()
        if (!controller.signal.aborted) {
          setData(next)
          mark(query)
        }
      })
      .catch(() => {
        if (!controller.signal.aborted) fail(true)
      })
    return () => controller.abort()
  }, [id, query])
  if (!data)
    return (
      <small>
        {failed ? 'Comparison unavailable.' : 'Measuring decisions…'}
      </small>
    )
  const metrics = panels[panel]
  return (
    <>
      <div className="cmp-controls">
        <label>
          After hour
          <input
            min="0"
            max={tick}
            type="number"
            value={Math.min(start, tick)}
            onChange={(e) =>
              from(Math.min(tick, Math.max(0, Math.trunc(+e.target.value))))
            }
          />
        </label>
        {['actor', 'model', 'developer', 'lineage', 'trait', 'action'].map(
          (field) => (
            <label key={field}>
              {field === 'trait'
                ? 'Trait ≥ 0.5'
                : field === 'actor'
                  ? 'Agent'
                  : field === 'action'
                    ? 'Event type'
                    : field[0].toUpperCase() + field.slice(1)}
              <select
                value={filters[field] || ''}
                onChange={(e) =>
                  filter({ ...filters, [field]: e.target.value })
                }
              >
                <option value="">All</option>
                {Array.from(
                  new Set([...(data.facets[field] || []), filters[field]]),
                )
                  .filter(Boolean)
                  .map((value) => (
                    <option key={value}>{value}</option>
                  ))}
              </select>
            </label>
          ),
        )}
        <button
          onClick={() => {
            filter({})
            from(undefined)
          }}
        >
          Latest day
        </button>
      </div>
      <button onClick={() => from(0)}>From the beginning</button>
      {measured !== query && !failed && (
        <small role="status">Updating comparison…</small>
      )}
      {failed && (
        <small role="alert">
          Refresh failed. Showing the previous measurement.
        </small>
      )}
      <div className="row">
        <div className="tabs">
          {Object.keys(panels).map((name) => (
            <button
              key={name}
              onClick={() => select(name)}
              aria-pressed={panel === name}
            >
              {name}
            </button>
          ))}
        </div>
        {measured === query && <Export value={data} title="Comparison" />}
      </div>
      <small>
        After hour {data.start} through {data.end} · {data.elapsed_seconds} s
        including pauses · {data.people.length} agents
      </small>
      {panel === 'Benchmarks' && (
        <small>
          Fraction of standardized challenges passed before launch. These
          results stay fixed across simulation periods.
        </small>
      )}
      {data.groups.length ? (
        <div className="cmp-scroll" tabIndex={0}>
          <table>
            <caption>
              {panel === 'Benchmarks'
                ? 'Model benchmark at creation'
                : 'Model means per agent, including inactive members'}
            </caption>
            <thead>
              <tr>
                <th>Model</th>
                {metrics.map((field) => (
                  <th key={field}>
                    {labels[field] || field.replaceAll('_', ' ')}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {data.groups.map((group) => (
                <tr key={group.model}>
                  <th scope="row">
                    {group.model}
                    <small>n = {group.n}</small>
                  </th>
                  {metrics.map((field) => {
                    const value = group.metrics[field]
                    const peak = Math.max(
                      ...data.groups.map((g) =>
                        Math.abs(g.metrics[field] || 0),
                      ),
                    )
                    return (
                      <td key={field}>
                        {value ?? '—'}
                        {value != null && peak > 0 && (
                          <span
                            style={{
                              width: (100 * Math.abs(value)) / peak + '%',
                              background: value < 0 ? '#f8c77e' : 'var(--mint)',
                            }}
                          />
                        )}
                      </td>
                    )
                  })}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : (
        <small>No matching agents.</small>
      )}
      <small>
        Bars show magnitude relative to the largest displayed value per column.
        Rates use pooled calls or decisions. A dash means unavailable. Event
        filters leave checkpoint values unchanged.
      </small>
      <small>
        Personal items and reciprocal friendships · Pearson r ={' '}
        {data.inventory_friends_pearson ?? 'unavailable'}. Descriptive
        association only. Simulated relationships do not establish
        consciousness.
      </small>
      <details>
        <summary>Individual results</summary>
        <div className="cmp-scroll">
          <table>
            <thead>
              <tr>
                <th>Agent</th>
                <th>Model</th>
                <th>Items</th>
                <th>Friends</th>
                <th>Offices</th>
                <th>Accepted / decisions</th>
              </tr>
            </thead>
            <tbody>
              {data.people.map((p) => (
                <tr key={p.actor}>
                  <th>
                    {p.name} · {p.actor}
                  </th>
                  <td>{p.model}</td>
                  <td>{p.inventory}</td>
                  <td>{p.friends}</td>
                  <td>{p.offices}</td>
                  <td>
                    {p.accepted} / {p.decisions}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </details>
      {measured === query &&
        data.study &&
        !data.study.startsWith('archipelago-') &&
        data.end > 0 && (
          <>
            <Validation key={id + data.end} id={id} end={data.end} />
            <Matched id={id} end={data.end} />
          </>
        )}
      {measured === query && data.start < data.end && (
        <Observer key={data.start + '-' + data.end} data={data} />
      )}
    </>
  )
}

export default function Comparison({ id, tick }: { id: string; tick: number }) {
  const [open, setOpen] = useState(false)
  return (
    <section className="comparison card" aria-label="Model comparison">
      <button aria-expanded={open} onClick={() => setOpen(!open)}>
        <ChartNoAxesCombined />
        {open ? 'Close model comparison' : 'Compare model groups'}
      </button>
      {open && <Panel id={id} tick={tick} />}
    </section>
  )
}
