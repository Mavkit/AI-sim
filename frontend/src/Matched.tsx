import { useEffect, useState } from 'react'
import { Download } from 'lucide-react'

type Trial = { id: string; name: string; tick: number; study?: string }
type Result = {
  founders_only?: boolean
  turns_per_actor: number
  transitions: {
    from: string
    to: string
    n: number
    mean_delta: Record<string, number>
  }[]
}
const columns = {
  accepted: 'Accepted',
  inventory_change: 'Items',
  cooperation: 'Cooperative actions',
  trades: 'Trades',
  friends: 'Friends',
  offices: 'Offices',
}

function Pair({ id, end }: { id: string; end: number }) {
  const [runs, setRuns] = useState<Trial[]>()
  const [other, setOther] = useState('')
  const [error, setError] = useState('')
  const [result, setResult] = useState<Result>()
  const [loading, setLoading] = useState(false)
  useEffect(() => {
    const controller = new AbortController()
    async function load() {
      try {
        const r = await fetch('/api/trials', {
          signal: controller.signal,
          cache: 'no-store',
        })
        if (!r.ok) throw Error()
        const data = await r.json()
        setRuns(
          data.runs.filter(
            (run: Trial) => run.study && run.id !== id && run.tick >= end,
          ),
        )
      } catch {
        if (!controller.signal.aborted) setError('Could not load study runs.')
      }
    }
    load()
    return () => controller.abort()
  }, [id, end])
  async function compare() {
    setLoading(true)
    setResult(undefined)
    setError('')
    try {
      const r = await fetch(
        '/api/runs/' +
          encodeURIComponent(id) +
          '/matched/' +
          encodeURIComponent(other) +
          '?end=' +
          end,
        { cache: 'no-store' },
      )
      const data = await r.json()
      if (r.ok) setResult(data)
      else
        setError(
          typeof data.detail === 'string'
            ? data.detail
            : 'Cannot match these studies.',
        )
    } catch {
      setError('Comparison unavailable.')
    } finally {
      setLoading(false)
    }
  }
  return (
    <>
      <small>
        All agents from hour 1 through {end}. The comparison checks starting
        conditions, settings, turn schedules and recorded model revisions. Table
        filters above do not apply.
      </small>
      {runs?.length === 0 ? (
        <small>No other study has reached hour {end}.</small>
      ) : (
        runs && (
          <div className="cmp-controls">
            <label>
              Second study
              <select
                disabled={loading}
                value={other}
                onChange={(e) => {
                  setOther(e.target.value)
                  setResult(undefined)
                  setError('')
                }}
              >
                <option value="">Choose a run</option>
                {runs.map((r) => (
                  <option key={r.id} value={r.id}>
                    {r.name} · {r.id.slice(0, 8)}
                  </option>
                ))}
              </select>
            </label>
            <button disabled={!other || loading} onClick={compare}>
              {loading ? 'Checking turns…' : 'Match agents'}
            </button>
          </div>
        )
      )}
      {error && <small role="alert">{error}</small>}
      {result && (
        <>
          <div className="row">
            <strong>
              {result.turns_per_actor}{' '}
              {result.founders_only
                ? 'scheduled rounds · matched founders only'
                : 'turns per agent in each run'}
            </strong>
            <a
              href={
                'data:application/json;charset=utf-8,' +
                encodeURIComponent(JSON.stringify(result, null, 2))
              }
              download={'matched-' + id + '-' + other + '-' + end + '.json'}
            >
              <Download />
              Matched JSON
            </a>
          </div>
          <div className="cmp-scroll" tabIndex={0}>
            <table>
              <caption>
                Mean change per matched agent · second study minus current study
              </caption>
              <thead>
                <tr>
                  <th>Current → second</th>
                  <th>Agents</th>
                  {Object.values(columns).map((label) => (
                    <th key={label}>{label}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {result.transitions.map((row) => (
                  <tr key={row.from + '→' + row.to}>
                    <th scope="row">
                      {row.from} → {row.to}
                    </th>
                    <td>{row.n}</td>
                    {Object.keys(columns).map((field) => (
                      <td key={field}>
                        {row.mean_delta[field] > 0 ? '+' : ''}
                        {row.mean_delta[field]}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <small>
            Shared events and other agents’ choices can affect each result.
            Repeat across independent seeds before drawing conclusions.
          </small>
        </>
      )}
    </>
  )
}

export default function Matched({ id, end }: { id: string; end: number }) {
  const [open, setOpen] = useState(false)
  return (
    <details onToggle={(e) => setOpen(e.currentTarget.open)}>
      <summary>Match agents across studies</summary>
      {open && <Pair key={id + '-' + end} id={id} end={end} />}
    </details>
  )
}
