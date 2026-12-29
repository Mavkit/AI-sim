import { useState, type FormEvent } from 'react'
import { Plus, X } from 'lucide-react'

export type Studies = Record<string, [string, Record<string, number>]>
type Arm = {
  name: string
  seconds: number
  timing_samples?: number
  assignments: Record<string, string>
  versions: Record<string, string>
}

const settings = [
  ['seed', 'World seed', 41, -Number.MAX_SAFE_INTEGER, Number.MAX_SAFE_INTEGER],
  [
    'assignment_seed',
    'Assignment seed',
    41,
    -Number.MAX_SAFE_INTEGER,
    Number.MAX_SAFE_INTEGER,
  ],
  ['decision_interval', 'Hours per round', 4, 1, 24],
  ['context_limit', 'Context tokens', 4096, 4096, 32768],
  ['concurrency', 'Parallel calls', 1, 1, 4],
  ['keep_alive_seconds', 'Keep alive (s)', 300, 0, 3600],
  ['memory_limit_gib', 'Memory cap (GiB)', '', 1, 1024],
  ['max_tokens', 'Total token cap', '', 4096, Number.MAX_SAFE_INTEGER],
] as const

export default function Study({
  templates,
  blocked,
  create,
}: {
  templates: Studies
  blocked: boolean
  create: (body: Record<string, unknown>) => void
}) {
  const [id, setId] = useState('002')
  const [groups, setGroups] = useState(() => Object.entries(templates[id][1]))
  const shared = id === '006'
  const [preset, setPreset] = useState('Grand')
  const [growth, setGrowth] = useState(false)
  const [hours, setHours] = useState('24')
  const [review, setReview] = useState<{
    body: Record<string, unknown>
    arms: Arm[]
  }>()
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()
    if (busy || blocked) return
    if (review) {
      create({
        ...review.body,
        reviewed_versions: Object.assign(
          {},
          ...review.arms.map((arm) => arm.versions),
        ),
      })
      return
    }
    const data = new FormData(e.currentTarget)
    const rows = groups.map(([name, n]) => [name.trim(), n] as const)
    if (!shared && new Set(rows.map(([name]) => name)).size !== rows.length) {
      setError('Combine duplicate model rows.')
      return
    }
    const body: Record<string, unknown> = {
      template: id,
      ...(shared
        ? {
            islands: rows.map(([model]) => model),
            inhabitants: rows[0][1],
            geography: {
              climate: data.get('climate'),
              distance: Number(data.get('distance')),
              area: Number(data.get('area')),
              resources: Number(data.get('resources')),
              growth,
              limit: Number(data.get('limit')),
              descent: data.get('descent'),
              aging_days: Number(data.get('aging_days')),
              lifespan: Number(data.get('lifespan')),
            },
          }
        : { groups: Object.fromEntries(rows) }),
      duration_hours: Number(hours),
      language: data.get('language'),
      reasoning: data.get('reasoning'),
    }
    if (shared && data.get('capabilities')) {
      try {
        Object.assign(body.geography as object, {
          capabilities: JSON.parse(String(data.get('capabilities'))),
        })
      } catch {
        setError('Enter a JSON object of capability names and required effort.')
        return
      }
    }
    for (const [key] of settings)
      if (data.get(key)) body[key] = Number(data.get(key))
    if (data.get('observer_model'))
      body.observer_model = data.get('observer_model')
    if (data.get('deadline'))
      body.deadline = Math.floor(
        new Date(String(data.get('deadline'))).getTime() / 1000,
      )
    setBusy(true)
    setError('')
    try {
      const response = await fetch('/api/trials/preview', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'X-Genesis': '1' },
        body: JSON.stringify(body),
      })
      const result = await response.json()
      if (!response.ok)
        throw new Error(
          typeof result.detail === 'string'
            ? result.detail
            : (result.detail?.[0]?.msg ?? 'Check study settings.'),
        )
      setReview({ body, arms: result })
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Preview failed.')
    } finally {
      setBusy(false)
    }
  }
  return (
    <form
      className="study"
      onSubmit={submit}
      onChange={(event) => {
        if (
          shared &&
          event.target instanceof HTMLInputElement &&
          event.target.type === 'number' &&
          !event.target.name
        )
          setPreset('Custom')
        setReview(undefined)
        setError('')
      }}
    >
      <fieldset disabled={busy || blocked}>
        <div className="row">
          <label>
            Research design
            <select
              value={id}
              onChange={(e) => {
                const key = e.target.value
                setId(key)
                if (key === '006') {
                  setHours('87600')
                  setPreset('Grand')
                  setGrowth(false)
                } else if (shared) setHours('24')
                setGroups(Object.entries(templates[key][1]))
              }}
            >
              {Object.entries(templates).map(([key, [title]]) => (
                <option key={key} value={key}>
                  {key} · {title}
                </option>
              ))}
            </select>
          </label>
          <strong>
            {groups.reduce((n, [, size]) => n + size, 0)} adults per world
          </strong>
        </div>
        <small>
          {shared
            ? 'One island per row. Equal starting populations. Repeat a tag to use it on multiple islands. Only benchmarked local models can run.'
            : id === '004'
              ? 'One isolated world per model. Group counts set the combined population of each world. Run worlds one at a time.'
              : id === '005'
                ? 'Two worlds with identical people. Every adult changes model in the second world.'
                : 'All adults start together on the beach with equal supplies and optional institutions.'}
        </small>
        {shared && (
          <div className="runner-fields">
            <label>
              Experiment preset
              <select
                value={preset}
                onChange={(e) => {
                  const key = e.target.value
                  setPreset(key)
                  const selected: Record<string, number[]> = {
                    Technical: [2, 24],
                    Small: [5, 720],
                    Standard: [10, 8760],
                    Grand: [20, 87600],
                  }
                  if (selected[key]) {
                    const [n, d] = selected[key]
                    setGroups(
                      Object.keys(templates[id][1]).map((name) => [name, n]),
                    )
                    setHours(String(d))
                    setGrowth(false)
                  }
                }}
              >
                <option value="Technical">Technical Smoke Test</option>
                {['Small', 'Standard', 'Grand', 'Custom'].map((p) => (
                  <option key={p} value={p}>
                    {p} Civilization Experiment
                  </option>
                ))}
              </select>
            </label>
            <label>
              Climate
              <select name="climate">
                <option>mild</option>
                <option>rough</option>
                <option>dry</option>
              </select>
            </label>
            {(
              [
                ['area', 'Area per island', 10, 1, 100],
                ['distance', 'Sea distance (hours)', 8, 1, 240],
                ['resources', 'Resource scale (%)', 100, 0, 10000],
                ['limit', 'Population cap', 150, 2, 500],
                ['aging_days', 'Days per biological year', 365, 1, 365],
                ['lifespan', 'Lifespan (years)', 85, 69, 120],
              ] as const
            ).map(([key, title, value, min, max]) => (
              <label key={key}>
                {title}
                <input
                  type="number"
                  name={key}
                  defaultValue={value}
                  min={min}
                  max={max}
                  required
                />
              </label>
            ))}
            <label>
              Population growth
              <input
                type="checkbox"
                disabled={preset === 'Technical'}
                checked={growth}
                onChange={(e) => setGrowth(e.target.checked)}
              />
            </label>
            <label>
              Descendant model
              <select name="descent">
                <option>initiator</option>
                <option>partner</option>
                <option>random</option>
              </select>
            </label>
            <label>
              Capability registry (optional JSON replacement)
              <input
                name="capabilities"
                placeholder='{"storage":{"effort":2,"materials":{"wood":1}}}'
              />
            </label>
          </div>
        )}
        <div className="study-groups">
          {groups.map(([name, size], i) => (
            <div key={i}>
              {shared && <strong>{String.fromCharCode(65 + i)}</strong>}
              <input
                required
                aria-label={'Model ' + (i + 1)}
                value={name}
                onChange={(e) =>
                  setGroups(
                    groups.map((v, j) =>
                      i === j ? [e.target.value, size] : v,
                    ),
                  )
                }
              />
              <input
                required
                aria-label={'Group size ' + (i + 1)}
                type="number"
                min="1"
                max="100"
                value={size || ''}
                onChange={(e) =>
                  setGroups(
                    groups.map((v, j) =>
                      shared
                        ? [v[0], Number(e.target.value)]
                        : i === j
                          ? [name, Number(e.target.value)]
                          : v,
                    ),
                  )
                }
              />
              <button
                type="button"
                disabled={groups.length <= (shared ? 2 : 1)}
                aria-label={'Remove group ' + (i + 1)}
                onClick={() => {
                  if (shared) setPreset('Custom')
                  setGroups(groups.filter((_, j) => j !== i))
                  setReview(undefined)
                }}
              >
                <X />
              </button>
            </div>
          ))}
          <button
            type="button"
            disabled={groups.length >= (shared ? 8 : 20)}
            onClick={() => {
              if (shared) setPreset('Custom')
              setGroups([...groups, ['', shared ? groups[0][1] : 1]])
              setReview(undefined)
            }}
          >
            <Plus /> {shared ? 'Add island' : 'Add group'}
          </button>
        </div>
        <div className="runner-fields">
          <label>
            Duration (hours)
            <input
              required
              type="number"
              value={hours}
              min="1"
              max={shared ? 87600 : 8760}
              onChange={(e) => setHours(e.target.value)}
            />
          </label>
          <label>
            Communication
            <input
              name="language"
              defaultValue="English"
              required
              list="languages"
            />
          </label>
          <datalist id="languages">
            {['English', 'Norwegian', 'Danish'].map((l) => (
              <option key={l}>{l}</option>
            ))}
          </datalist>
          <label>
            Local stopping time
            <input type="datetime-local" name="deadline" />
          </label>
        </div>
        <div className="study-presets">
          {!shared &&
            [1, 7, 30, 90, 365].map((d) => (
              <button
                type="button"
                key={d}
                aria-pressed={Number(hours) === 24 * d}
                onClick={() => {
                  setHours(String(d * 24))
                  setReview(undefined)
                }}
              >
                {d} {d === 1 ? 'day' : 'days'}
              </button>
            ))}
        </div>
        <details>
          <summary>Seeds, inference limits and local observer</summary>
          <div className="runner-fields">
            {settings.map(([key, title, value, min, max]) => (
              <label key={key}>
                {title}
                <input
                  type="number"
                  name={key}
                  min={min}
                  max={max}
                  required={value !== ''}
                  defaultValue={value}
                  placeholder="Automatic"
                />
              </label>
            ))}
            <label>
              Reasoning
              <select name="reasoning">
                {['off', 'low', 'medium', 'high'].map((v) => (
                  <option key={v}>{v}</option>
                ))}
              </select>
            </label>
            <label>
              Daily and final observer
              <input
                name="observer_model"
                placeholder="Off · e.g. gpt-oss:20b"
              />
            </label>
          </div>
          <small>
            Use a reasoning level only if every model supports it. Empty token
            cap means no additional limit. Observer commentary requires a
            benchmarked local model.
          </small>
        </details>
        {review && (
          <div className="study-review">
            {review.arms.map((arm) => (
              <details key={arm.name}>
                <summary>
                  {arm.name} · ~{Math.ceil(arm.seconds / 60)} min
                </summary>
                <small>
                  {arm.timing_samples
                    ? arm.timing_samples +
                      ' prior study calls with matching settings'
                    : 'Based on benchmark probes. Full prompts and model switching may take substantially longer.'}
                </small>
                {Object.entries(arm.assignments)
                  .sort()
                  .map(([actor, model]) => (
                    <div key={actor}>
                      {actor} · {model} · {arm.versions[model].slice(0, 12)}
                    </div>
                  ))}
              </details>
            ))}
            <small>
              Serial estimate from measured mean response times. Switching,
              storage, observer calls, contention and token limits can change
              elapsed time.
            </small>
          </div>
        )}
        {error && <div role="alert">{error}</div>}
        <div className="row">
          <small>
            Requires repeated benchmarks for every pinned version. All worlds
            start paused.
          </small>
          <button className="primary" type="submit">
            {busy
              ? 'Checking…'
              : review
                ? 'Create paused study'
                : 'Check models and estimate'}
          </button>
        </div>
      </fieldset>
    </form>
  )
}
