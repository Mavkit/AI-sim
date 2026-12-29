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
    if (new Set(rows.map(([name]) => name)).size !== rows.length) {
      setError('Combine duplicate model rows.')
      return
    }
    const body: Record<string, unknown> = {
      template: id,
      groups: Object.fromEntries(rows),
      duration_hours: Number(hours),
      language: data.get('language'),
      reasoning: data.get('reasoning'),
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
      onChange={() => {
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
          {id === '004'
            ? 'One isolated world per model. Group counts set the combined population of each world. Run worlds one at a time.'
            : id === '005'
              ? 'Two worlds with identical people. Every adult changes model in the second world.'
              : 'All adults start together on the beach with equal supplies and optional institutions.'}
        </small>
        <div className="study-groups">
          {groups.map(([name, size], i) => (
            <div key={i}>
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
                      i === j ? [name, Number(e.target.value)] : v,
                    ),
                  )
                }
              />
              <button
                type="button"
                disabled={groups.length === 1}
                aria-label={'Remove group ' + (i + 1)}
                onClick={() => {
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
            disabled={groups.length >= 20}
            onClick={() => {
              setGroups([...groups, ['', 1]])
              setReview(undefined)
            }}
          >
            <Plus /> Add group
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
              max="8760"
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
          {[1, 7, 30, 90, 365].map((d) => (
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
