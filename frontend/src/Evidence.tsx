import { useEffect, useState, type FormEvent } from 'react'
import { ChartNoAxesCombined, Download, GitFork, RefreshCw } from 'lucide-react'
import './evidence.css'

type Run = { id: string; name: string; tick: number }
type Metrics = Record<string, number>
type Props = { id: string; tick: number; sites?: string[] }
const path = (id: string) => '/api/runs/' + encodeURIComponent(id)
const labels: Record<string, string> = {
  tick: 'Hour',
  interventions: 'Researcher interventions',
  population: 'Population',
  decisions: 'Decisions',
  accepted: 'Accepted',
  rejected: 'Rejected',
  provider_errors: 'Provider errors',
  social_actions: 'Social actions',
  messages: 'Messages',
  gifts: 'Gifts',
  offers: 'Offers',
  trades: 'Trades',
  consumptions: 'Units consumed',
  relationship_changes: 'Relationship changes',
  inventory_units: 'Inventory units',
  inventory_gini: 'Inventory Gini',
  resources: 'Units at natural sites',
  proposals: 'Proposals',
  institutions_built: 'Institutions built',
  active_institutions: 'Active institutions',
  organizations: 'Organizations',
  motions: 'Motions',
  votes: 'Votes',
  levies: 'Levies',
  disbursements: 'Disbursements',
  sales: 'Sales',
  jobs: 'Jobs',
  loans: 'Loans',
  repayments: 'Repayments',
  defaults: 'Defaults',
  treasury_units: 'Treasury units',
  escrow_units: 'Escrow units',
  model_calls: 'Model calls',
  incomplete_usage: 'Calls with incomplete token counts',
  input_tokens: 'Reported input tokens',
  output_tokens: 'Reported output tokens',
  budget_tokens: 'Tokens charged',
}

function useEvidence<T>(url: string, revision: number) {
  const [result, setResult] = useState<{
    url: string
    revision: number
    value?: T
    failed?: boolean
  }>()
  useEffect(() => {
    if (!url) return
    const controller = new AbortController()
    async function load() {
      try {
        const res = await fetch(url, {
          cache: 'no-store',
          signal: AbortSignal.any([
            controller.signal,
            AbortSignal.timeout(30000),
          ]),
        })
        if (!res.ok) throw new Error()
        const value: T = await res.json()
        if (!controller.signal.aborted) setResult({ url, revision, value })
      } catch {
        if (!controller.signal.aborted)
          setResult({ url, revision, failed: true })
      }
    }
    void load()
    return () => controller.abort()
  }, [url, revision])
  return result?.url === url && result.revision === revision
    ? result
    : undefined
}

function Fork({
  id,
  tick,
  enabled,
  sites,
  refresh,
}: {
  id: string
  tick: number
  sites: string[]
  enabled: boolean
  refresh: () => void
}) {
  const [alter, setAlter] = useState(false)
  const [hour, change] = useState(String(tick))
  const [pending, setPending] = useState(false)
  const [branch, setBranch] = useState('')
  const [error, setError] = useState('')
  const valid =
    hour !== '' &&
    Number.isInteger(Number(hour)) &&
    Number(hour) >= 0 &&
    Number(hour) <= tick
  async function fork(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!enabled || pending || !valid) return
    const values = new FormData(event.currentTarget)
    const variant = alter
      ? {
          change: {
            location: values.get('location'),
            resource: values.get('resource'),
            quantity: Number(values.get('quantity')),
          },
        }
      : {}
    setPending(true)
    setBranch('')
    setError('')
    try {
      const result = await fetch(path(id) + '/fork', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'X-Genesis': '1' },
        body: JSON.stringify({ tick: Number(hour), ...variant }),
        signal: AbortSignal.timeout(60000),
      })
      const data = await result.json()
      if (result.ok && typeof data.id === 'string' && data.id) {
        setBranch(data.id)
        refresh()
      } else {
        setError(
          typeof data.detail === 'string'
            ? data.detail
            : 'Could not create a branch from this hour.',
        )
      }
    } catch {
      setError(
        'Branch creation could not be confirmed. Check saved runs before retrying.',
      )
    } finally {
      setPending(false)
    }
  }
  return (
    <>
      <form onSubmit={fork}>
        <label>
          Checkpoint hour
          <input
            type="number"
            min={0}
            max={tick}
            required
            step={1}
            value={hour}
            onChange={(e) => change(e.target.value)}
            disabled={!enabled || pending}
          />
        </label>
        {!!sites.length && enabled && (
          <>
            <label>
              <input
                type="checkbox"
                checked={alter}
                onChange={(e) => setAlter(e.target.checked)}
              />{' '}
              Change resources in branch
            </label>
            {alter && (
              <>
                <small>
                  Replace local stock at the beginning of hour{' '}
                  {Number(hour) + 1}. Zero creates a shortage.
                </small>
                <label>
                  Site
                  <select name="location">
                    {sites.map((s) => (
                      <option key={s}>{s}</option>
                    ))}
                  </select>
                </label>
                <label>
                  Resource
                  <select name="resource">
                    {['food', 'water', 'wood'].map((s) => (
                      <option key={s}>{s}</option>
                    ))}
                  </select>
                </label>
                <label>
                  New quantity
                  <input
                    name="quantity"
                    type="number"
                    required
                    min="0"
                    max="1000000000"
                    defaultValue="0"
                  />
                </label>
              </>
            )}
          </>
        )}
        <button type="submit" disabled={!enabled || pending || !valid}>
          <GitFork />
          {pending ? 'Forking…' : 'Fork run'}
        </button>
      </form>
      {branch && (
        <small className="green" role="status">
          Created branch {branch}
        </small>
      )}
      {error && <div role="alert">{error}</div>}
    </>
  )
}

function format(value: number | undefined) {
  return typeof value === 'number' && Number.isFinite(value)
    ? value.toLocaleString(undefined, { maximumFractionDigits: 6 })
    : '—'
}

function Tools({ id, tick, sites = [] }: Props) {
  const [revision, update] = useState(0)
  const [other, choose] = useState('')
  const refresh = () => update((r) => r + 1)
  const policy = useEvidence<{ readonly: boolean }>('/api/trials', revision)
  const runs = useEvidence<Run[]>('/api/runs', revision)
  const current = useEvidence<Metrics>(path(id) + '/metrics', revision)
  const comparison = useEvidence<Metrics>(
    other ? path(other) + '/metrics' : '',
    revision,
  )
  const locked = policy?.value?.readonly !== false
  return (
    <div className="ev-grid">
      <div>
        <h2>Export evidence</h2>
        <div className="ev-files">
          {['json', 'csv', 'markdown'].map((type) => (
            <a key={type} href={path(id) + '/export/' + type} download>
              <Download />
              {type === 'markdown' ? 'Markdown' : type.toUpperCase()}
            </a>
          ))}
          {[1, 7].map((days) => {
            const label = days === 1 ? 'Daily digest' : 'Weekly digest'
            return tick >= days * 24 ? (
              <a key={days} href={path(id) + '/periods/' + days} download>
                <Download />
                {label}
              </a>
            ) : (
              <small key={days}>
                {label} available at hour {days * 24}
              </small>
            )
          })}
        </div>
        <small>
          Markdown digests cover completed days or weeks only. Keep downloads
          private. They may contain messages and personal histories.
        </small>
        <h2>Branch from a checkpoint</h2>
        <small>
          {policy?.failed
            ? 'Cannot verify permissions.'
            : policy?.value?.readonly
              ? 'Observation only. Branching is disabled.'
              : 'Create a separate run without changing this one.'}
        </small>
        <Fork
          sites={sites}
          id={id}
          tick={tick}
          enabled={!locked}
          refresh={refresh}
        />
      </div>
      <div>
        <div className="row">
          <h2>Run metrics</h2>
          <button onClick={refresh}>
            <RefreshCw />
            Refresh metrics
          </button>
        </div>
        <label>
          Compare with
          <select
            disabled={!runs?.value}
            value={other}
            onChange={(e) => choose(e.target.value)}
          >
            <option value="">Selected run only</option>
            {runs?.value
              ?.filter((run) => run.id !== id)
              .map((run) => (
                <option value={run.id} key={run.id}>
                  {run.name} · Hour {run.tick} · {run.id}
                </option>
              ))}
          </select>
        </label>
        {runs?.failed && (
          <small className="amber">
            Run list unavailable. Refresh to retry.
          </small>
        )}
        {current?.failed || comparison?.failed ? (
          <small className="amber">
            Metrics unavailable. Refresh to retry.
          </small>
        ) : !current?.value || (other && !comparison?.value) ? (
          <small>Loading metrics…</small>
        ) : (
          <>
            <small>
              Metrics reflect the latest checkpoint at the time of each read.
              Refresh to include new activity.
            </small>
            <div
              className="ev-scroll"
              tabIndex={0}
              role="region"
              aria-label="Recorded metrics"
            >
              <table>
                <thead>
                  <tr>
                    <th scope="col">Metric</th>
                    <th scope="col" title={id}>
                      Selected · {id.slice(0, 8)}
                    </th>
                    {other && (
                      <th scope="col" title={other}>
                        Other · {other.slice(0, 8)}
                      </th>
                    )}
                  </tr>
                </thead>
                <tbody>
                  {Object.entries(labels).map(([key, label]) => (
                    <tr key={key}>
                      <th scope="row">{label}</th>
                      <td>{format(current.value?.[key])}</td>
                      {other && <td>{format(comparison?.value?.[key])}</td>}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </>
        )}
      </div>
    </div>
  )
}

export default function Evidence({ id, tick, sites }: Props) {
  const [open, setOpen] = useState(false)
  return (
    <section className="evidence" aria-label="Research tools">
      <button aria-expanded={open} onClick={() => setOpen(!open)}>
        <ChartNoAxesCombined />
        {open ? 'Close research tools' : 'Research tools'}
      </button>
      {open && <Tools sites={sites} key={id} id={id} tick={tick} />}
    </section>
  )
}
