import { request, type Status } from './api'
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
  saved,
  models,
  refreshModels,
  blocked,
  create,
}: {
  saved?: Status['study_models']
  models?: Status['models']
  refreshModels?: () => Promise<void>
  templates: Studies
  blocked: boolean
  create: (body: Record<string, unknown>) => void
}) {
  const [id, setId] = useState('002')
  const rowsFor = (key: string) =>
    key === '006H' ||
    key === '006I' ||
    key === '006J' ||
    key === '006K' ||
    key === '006L' ||
    key === '006M' ||
    key === '006N'
      ? Object.entries(templates[key][1])
      : (saved?.[key]?.rows ?? Object.entries(templates[key][1]))
  const [groups, setGroups] = useState(() => rowsFor(id))
  const [observer, setObserver] = useState(saved?.[id]?.observer ?? '')
  const extended = id === '006E'
  const legacy = id === '006N'
  const civic = id === '006M' || legacy
  const aid = id === '006L' || civic
  const explicit = id === '006K' || aid
  const scarcity = id === '006J' || explicit
  const learning = id === '006I' || scarcity
  const mixed = id === '006H' || learning
  const ecology = id === '006G' || mixed
  const agency = id === '006F' || ecology
  const centuries = extended || agency
  const generations = id === '006D' || centuries
  const social = id === '006B' || id === '006C' || generations
  const shared = id === '006' || social
  const [preset, setPreset] = useState('Grand')
  const [growth, setGrowth] = useState(false)
  const [hours, setHours] = useState('24')
  const [review, setReview] = useState<{
    body: Record<string, unknown>
    arms: Arm[]
  }>()
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  function modelSettings() {
    const rows = groups.map(([name, n]) => [name.trim(), n] as const)
    if (!shared && new Set(rows.map(([name]) => name)).size !== rows.length) {
      setError('Combine duplicate model rows.')
      return
    }
    return {
      template: id,
      ...(observer.trim() && { observer_model: observer.trim() }),
      ...(shared
        ? {
            islands: (mixed ? rows.slice(0, 5) : rows).map(([name]) => name),
            inhabitants: rows[0][1],
          }
        : { groups: Object.fromEntries(rows) }),
    }
  }
  async function saveModels() {
    setError('')
    const settings = modelSettings()
    if (!settings) return
    setBusy(true)
    try {
      await request('study-models', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'X-Genesis': '1' },
        body: JSON.stringify(settings),
      })
      await refreshModels?.()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to save models.')
    } finally {
      setBusy(false)
    }
  }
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
    const selection = modelSettings()
    if (!selection) return
    const body: Record<string, unknown> = {
      ...selection,
      ...(shared && {
        geography: {
          climate: data.get('climate'),
          distance: Number(data.get('distance')),
          area: Number(data.get('area')),
          resources: Number(data.get('resources')),
          growth,
          limit: Number(data.get('limit')),
          descent: data.get('descent'),
          aging_days: agency
            ? 5
            : generations
              ? 1
              : Number(data.get('aging_days')),
          lifespan: Number(data.get('lifespan')),
        },
      }),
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
                if (
                  key === '006E' ||
                  key === '006F' ||
                  key === '006G' ||
                  key === '006H' ||
                  key === '006I' ||
                  key === '006J' ||
                  key === '006K' ||
                  key === '006L' ||
                  key === '006M' ||
                  key === '006N'
                ) {
                  setHours(key === '006E' ? '800' : '24000')
                  setPreset('Extended')
                  setGrowth(true)
                } else if (key === '006B' || key === '006C' || key === '006D') {
                  setHours('168')
                  setPreset(saved?.[key] ? 'Custom' : 'Week')
                  setGrowth(key === '006D')
                } else if (key === '006') {
                  setHours('87600')
                  setPreset(saved?.[key] ? 'Custom' : 'Grand')
                  setGrowth(false)
                } else if (shared) setHours('24')
                setGroups(rowsFor(key))
                setObserver(saved?.[key]?.observer ?? '')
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
          {aid
            ? 'All five islands start with the same mix of six models. Counts below are per island. Val, Finn and Gus keep their Munin model on Island D with the original world seed of 41. Other model slots are shuffled by assignment seed.'
            : mixed
              ? 'Five islands with 20 founders each. Island E shares one beach and ecosystem between 10 Gemma and 10 IBM Granite residents. The assignment seed determines which founders change model. All five islands get local resource guidance and one chance to reconsider conflicting choices. This can add model calls beyond the estimate.'
              : shared
                ? 'One island per row. Equal starting populations. Repeat a tag to use it on multiple islands. Only benchmarked local models can run.'
                : id === '004'
                  ? 'One isolated world per model. Group counts set the combined population of each world. Run worlds one at a time.'
                  : id === '005'
                    ? 'Two worlds with identical people. Every adult changes model in the second world.'
                    : 'All adults start together on the beach with equal supplies and optional institutions.'}
        </small>
        {legacy && (
          <small>
            Residents remember local losses and quieter places. Adults can
            express interest, invite a partner and choose whether to raise
            children. Teaching and writing can also preserve their legacy.
          </small>
        )}
        {civic && (
          <small>
            Voluntary councils can vote on beliefs, specialties, envoys,
            treaties and war. Residents must travel to trade or contest distant
            land. No nation, enemy or mission is assigned. Follow events in
            Island Reports → Civilizations.
          </small>
        )}
        {aid && (
          <small>
            Residents notice earlier signs of distress and remember requests,
            gifts and promises. They decide whether to share, teach or develop
            communal storage. Local skills and untaught methods can disappear
            with their holders.
          </small>
        )}
        {explicit && (
          <small>
            Each harvest names its resource. Residents can see depleted supplies
            and recall earlier sources. If the final action still conflicts with
            the summary, no substitute is harvested. Residents can notice signs
            on the horizon and fish offshore if they invent and produce water
            transport. Offshore trips risk injury. Personal preferences,
            attachment, aging and caregiving shape voluntary family decisions.
            Adults sleep at night by default. Residents can see signs of
            distress in others. Severe stress needs to persist for illness to
            build up.
          </small>
        )}
        {scarcity && (
          <small>
            In 006J through 006N residents describe their own inventions without
            a research menu. Follow local discoveries, shared supplies and land
            recovery in Island Reports → Ecosystem.
          </small>
        )}
        {learning && (
          <small>
            Agents choose their own goals, keep plans and promises, remember
            failed attempts, gain experience and can donate wood to local
            projects. Nearby residents can see who carries supplies.
          </small>
        )}
        {ecology && (
          <small>
            Living ecosystems with distinct island resources, seasons, farming,
            spoilage and local trade. Wild boars can injure hunters after day
            one. Follow populations in Island Reports → Ecosystem.
          </small>
        )}
        {agency && (
          <small>
            200 biological years · 24,000 hours. Residents choose their own
            goals and can change them after new experiences. They remember
            danger, local deaths and family teachings. View individual goals in
            Island Reports → Society. With four hours per round, each year
            allows 30 scheduled decisions per adult. This is 30 times the
            scheduled rounds of 006E. Start with a short run to measure cost.
          </small>
        )}
        {extended && (
          <small>
            200 biological years · 800 simulated hours. This is an independent
            run with 006D’s founder traits and unique names across islands.
            Agents can continue conversations, address up to three neighbors,
            remember promises and negotiate. Agents select registered technology
            names for designs, including water transport for boats. Compare the
            first 168 hours against 006D using the same models, seeds and
            population.
          </small>
        )}
        {generations && (
          <small>
            Population growth is on.{' '}
            {agency
              ? 'Each year lasts 120 hours. Children become adults after 2,160 hours.'
              : 'Each four hours adds one biological year. Children become adults after 72 hours.'}{' '}
            Family members can inherit supplies. Contested claims can lead to
            death. View families and estates in Island Reports → Generations.
            New adults can increase runtime.
          </small>
        )}
        {(id === '006C' || generations) && (
          <small>
            Limited resources regrow daily. Hunger, thirst, exhaustion, exposure
            and illness can kill. Agents eat and drink from their supplies,
            sleep by resting, and build shelter by settling. Track health and
            happiness in Island Reports → Quality of Life.
          </small>
        )}
        {social && (
          <small>
            Agents can talk while working, stay silent, or help a neighbor test
            an invention. Nearby listeners can reply the next hour. The estimate
            excludes extra reply turns.{' '}
            {mixed ? (
              `Keep the ${legacy ? '006M' : civic ? '006L' : aid ? '006K' : explicit ? '006J' : scarcity ? '006I' : learning ? '006H' : '006G'} seeds and world settings for a matched comparison.`
            ) : (
              <>
                Keep the same models, order and settings as{' '}
                {ecology ? '006F' : agency ? '006E' : extended ? '006D' : '006'}{' '}
                for a matched comparison.
              </>
            )}
          </small>
        )}
        {shared && (
          <div className="runner-fields">
            <label>
              Experiment preset
              <select
                disabled={centuries}
                value={centuries ? 'Extended' : preset}
                onChange={(e) => {
                  const key = e.target.value
                  setPreset(key)
                  const selected: Record<string, number[]> = {
                    Technical: [2, 24],
                    Week: [20, 168],
                    Small: [5, 720],
                    Standard: [10, 8760],
                    Grand: [20, 87600],
                  }
                  if (selected[key]) {
                    const [n, d] = selected[key]
                    setGroups(groups.map(([name]) => [name, n]))
                    setHours(String(d))
                    setGrowth(generations)
                  }
                }}
              >
                {centuries && (
                  <option value="Extended">
                    200 years · {agency ? '24,000' : '800'} hours
                  </option>
                )}
                <option value="Week">One week · 20 per island</option>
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
            )
              .filter(([key]) => !generations || key !== 'aging_days')
              .map(([key, title, value, min, max]) => (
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
                disabled={generations || preset === 'Technical'}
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
        {mixed ? (
          <div className="study-groups">
            {groups.map(([name, n], i) => (
              <div key={name}>
                <strong>
                  {aid ? 'A–E' : String.fromCharCode(65 + Math.min(i, 4))}
                </strong>
                <span>
                  {name} × {aid ? n / 5 : n}
                </span>
              </div>
            ))}
          </div>
        ) : (
          <div className="study-groups">
            {groups.map(([name, size], i) => (
              <div key={i}>
                {shared && <strong>{String.fromCharCode(65 + i)}</strong>}
                <input
                  required
                  aria-label={'Model ' + (i + 1)}
                  list="study-model-list"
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
        )}
        <div className="runner-fields">
          <label>
            Duration (hours)
            <input
              required
              type="number"
              readOnly={centuries}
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
                  key={key === 'decision_interval' ? String(agency) : key}
                  readOnly={agency && key === 'decision_interval'}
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
                list="study-model-list"
                value={observer}
                onChange={(e) => setObserver(e.target.value)}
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
        {refreshModels && !mixed && (
          <>
            <datalist id="study-model-list">
              {models?.map((m) => (
                <option key={m.name} value={m.name} />
              ))}
            </datalist>
            <button type="button" onClick={saveModels}>
              Save study models
            </button>
            <small>
              {saved?.[id] &&
              saved[id].observer === observer &&
              JSON.stringify(saved[id].rows) === JSON.stringify(groups)
                ? 'Saved for this design.'
                : 'Saves model order, group sizes and observer for this design. Benchmark checks still apply.'}
            </small>
          </>
        )}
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
