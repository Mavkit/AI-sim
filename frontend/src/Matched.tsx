import { useEffect, useState } from 'react'
import { Download } from 'lucide-react'

type Trial = { id: string; name: string; tick: number; study?: string }
type Result = {
  social_pair?: boolean
  extended_pair?: boolean
  resource_pair?: boolean
  aid_pair?: boolean
  legacy_pair?: boolean
  civic_pair?: boolean
  scarcity_pair?: boolean
  learning_pair?: boolean
  mixed_pair?: boolean
  ecology_pair?: boolean
  agency_pair?: boolean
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
  children: 'Children per founder',
  contests: 'Contests',
  conflict_deaths: 'Conflict deaths per founder',
  deaths: 'Deaths per founder',
  messages: 'Messages delivered',
  reply_turns: 'Reply turns',
  designs: 'Designs',
  assistance: 'Project assists',
  departures: 'Departures',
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
          {result.legacy_pair && (
            <p>
              006M and 006N share founders and models. 006N adds local
              population memories, attraction and voluntary family decisions in
              conversation.
            </p>
          )}
          {result.civic_pair && (
            <small>
              006L and 006M start with the same people and model assignments.
              006M adds collective choices, territorial control, traditions and
              diplomacy. Compare founders at equal hours. See Island Reports for
              community outcomes.
            </small>
          )}
          {result.aid_pair && (
            <small>
              006K and 006L share the same founders. 006L changes both the mix
              of models on each island and how residents observe and remember
              help. This comparison cannot separate those effects. Descendants
              are excluded.
            </small>
          )}
          {result.resource_pair && (
            <small>
              006J and 006K share founders and models. 006K changes resource
              choices and feedback, checks message recipients and action
              history, adds coastal clues, offshore fishing and new family
              motivations, and changes sleep and illness. Differences may
              reflect any of these changes. Descendants are excluded.
            </small>
          )}
          {result.scarcity_pair && (
            <small>
              006I and 006J share founders and models. 006J changes discovery,
              resource use and environmental recovery together. Descendants are
              excluded.
            </small>
          )}
          {result.learning_pair && (
            <small>
              006H and 006I use the same founders and models. Only 006I adds
              learning and shared project supplies. Descendants are excluded.
            </small>
          )}
          {result.mixed_pair && (
            <small>
              006G and 006H share the same five islands and founders. In 006H,
              ten Island E founders switch to IBM Granite and all five islands
              receive resource guidance and decision checks. Either change may
              affect outcomes. Descendants are excluded.
            </small>
          )}
          {result.ecology_pair && (
            <small>
              006F and 006G share founders, model versions, elapsed hours and
              biological ages. Island resources and ecological rules differ.
              Compare population and ecosystem outcomes in Island Reports.
            </small>
          )}
          {result.agency_pair && (
            <small>
              Same founders and elapsed hours. At hour {end}, 006E has aged{' '}
              {Math.floor(end / 4)} years and 006F has aged{' '}
              {Math.floor(end / 120)}. Goals, awareness, memory and aging change
              together. Descendants are excluded from these founder averages.
            </small>
          )}
          {result.extended_pair && (
            <small>
              Founders match by ID and traits. 006E changes names, conversation
              rules and guidance for designs and boats. Any of these changes may
              affect the results. Results cover the first {end} hours of each
              run. Descendants are excluded from the matched founder averages.
            </small>
          )}
          {result.social_pair && (
            <small>
              006B through 006D allow extra reply turns, including silence.
              Accepted decisions include replies. Messages include speech during
              work. 006D also enables growth and accelerated aging. Children
              count for each parent. These differences reflect all changes
              between the selected experiments.
            </small>
          )}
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
