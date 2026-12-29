import { useState } from 'react'
import { Download } from 'lucide-react'

type Audit = {
  reference_allocation: boolean
  duration_reached: boolean
  fork: boolean
  verified_checkpoints: number
  scheduled_rounds: number
  turns_per_agent: number | null
  groups: {
    model: string
    population: number
    decisions: number
    distinct_actions: number
    benchmark_matches: boolean
    peak_resident_bytes: number | null
    resident_samples: number
    retries: number
    rejections: Record<string, number>
  }[]
}

export default function Validation({ id, end }: { id: string; end: number }) {
  const [result, setResult] = useState<Audit>()
  const [status, setStatus] = useState<'idle' | 'checking' | 'failed'>('idle')
  async function check() {
    setStatus('checking')
    try {
      const response = await fetch(
        '/api/runs/' + encodeURIComponent(id) + '/validation?end=' + end,
        { cache: 'no-store' },
      )
      if (!response.ok) throw Error()
      setResult(await response.json())
      setStatus('idle')
    } catch {
      setStatus('failed')
    }
  }
  return (
    <details>
      <summary>Verify replay and turn eligibility</summary>
      <small>
        Check all agents from the initial state through hour {end}, including
        their recorded model revisions. This reads saved responses and uses no
        inference.
      </small>
      {!result && (
        <button disabled={status === 'checking'} onClick={check}>
          {status === 'checking' ? 'Checking checkpoints…' : 'Verify study'}
        </button>
      )}
      {status === 'failed' && (
        <small role="alert">
          Verification unavailable or inconsistent. Check the local server,
          runtime version and recorded events.
        </small>
      )}
      {result && (
        <>
          <div className="row">
            <strong>
              {result.verified_checkpoints} checkpoints verified ·{' '}
              {result.turns_per_agent === null
                ? result.scheduled_rounds + ' rounds · eligible turns verified'
                : result.turns_per_agent + ' turns each'}
            </strong>
            <a
              href={
                'data:application/json;charset=utf-8,' +
                encodeURIComponent(JSON.stringify(result, null, 2))
              }
              download={'validation-' + id + '-' + end + '.json'}
            >
              <Download />
              Validation JSON
            </a>
          </div>
          <small>
            {result.reference_allocation
              ? 'Template allocation'
              : 'Custom allocation'}{' '}
            · {result.duration_reached ? 'Full duration' : 'Partial duration'} ·{' '}
            {result.fork ? 'Forked history' : 'Original run'}
          </small>
          <div className="cmp-scroll" tabIndex={0}>
            <table>
              <caption>Totals by assigned model through hour {end}</caption>
              <thead>
                <tr>
                  {[
                    'Model',
                    'Agents',
                    'Decisions',
                    'Rejected',
                    'Distinct accepted actions',
                    'Retries',
                    'Peak MiB',
                    'Memory samples',
                    'Benchmark matched',
                  ].map((t) => (
                    <th key={t}>{t}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {result.groups.map((g) => (
                  <tr key={g.model}>
                    <th scope="row">{g.model}</th>
                    <td>{g.population}</td>
                    <td>{g.decisions}</td>
                    <td>
                      {Object.values(g.rejections).reduce((a, b) => a + b, 0)}
                    </td>
                    <td>{g.distinct_actions}</td>
                    <td>{g.retries}</td>
                    <td>
                      {g.peak_resident_bytes === null
                        ? '—'
                        : Math.round(g.peak_resident_bytes / 2 ** 20)}
                    </td>
                    <td>{g.resident_samples}</td>
                    <td>{g.benchmark_matches ? 'Yes' : 'Unverified'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <small>
            Peak residency uses available post-call samples. A validated history
            can include rejected proposals. Validation does not score
            intelligence.
          </small>
        </>
      )}
    </details>
  )
}
