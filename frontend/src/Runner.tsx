import type { Status } from './api'
import { useCallback, useEffect, useRef, useState, type FormEvent } from 'react'
import { FlaskConical, Pause, Play, Plus, StepForward } from 'lucide-react'
import Study, { type Studies } from './Study'
import './runner.css'

type Run = {
  id: string
  name: string
  tick: number
  running: boolean
  finished: boolean
  decisions: number
  duration_hours?: number
  max_decisions?: number
  error: string | null
}
type Template = Limits & {
  id: string
  name: string
  institutions: boolean
  storehouses: boolean
  fixed_population: boolean
}
type Trials = {
  studies?: Studies
  readonly: boolean
  runs: Run[]
  templates?: Template[]
}
type Action = 'create' | 'start' | 'pause' | 'step' | 'stop'
type Limits = {
  seed: number
  population: number
  duration_hours: number
  decision_interval: number
  max_decisions: number
}

const fields: [keyof Limits, string, number, number, number][] = [
  ['seed', 'Seed', 41, Number.MIN_SAFE_INTEGER, Number.MAX_SAFE_INTEGER],
  ['population', 'Population', 20, 1, 100],
  ['duration_hours', 'Duration (hours)', 8760, 1, 8760],
  ['decision_interval', 'Decision interval (hours)', 4, 1, 24],
  ['max_decisions', 'Decision limit', 100, 1, 876000],
]

function phase(run: Run) {
  return run.finished ? 'Finished' : run.running ? 'Running' : 'Paused'
}

export default function Runner({
  busy,
  ready,
  host,
  editModels,
  refreshModels,
}: {
  host?: Status
  editModels?: (id: string) => void
  refreshModels?: () => Promise<void>
  busy: boolean
  ready: boolean
}) {
  const [trials, setTrials] = useState<Trials>()
  const [offline, setOffline] = useState(false)
  const [selected, setSelected] = useState('')
  const [pausing, setPausing] = useState<string>()
  const [delay, setDelay] = useState(0)
  const [study, setStudy] = useState(false)
  const [editing, setEditing] = useState(false)
  const [scenario, setScenario] = useState('')
  const [pending, setPending] = useState<Action>()
  const [error, setError] = useState('')
  const currentRequest = useRef(0)
  const refresh = useCallback(async () => {
    const request = ++currentRequest.current
    try {
      const response = await fetch('/api/trials', {
        cache: 'no-store',
        signal: AbortSignal.timeout(15000),
      })
      const data = await response.json()
      if (
        !response.ok ||
        typeof data?.readonly !== 'boolean' ||
        !Array.isArray(data.runs) ||
        (data.templates !== undefined && !Array.isArray(data.templates))
      )
        throw new Error()
      if (request === currentRequest.current) {
        setTrials(data)
        setOffline(false)
        const active = data.runs.find((r: Run) => r.running)
        if (active) setSelected(active.id)
        if (!active) setPausing(undefined)
      }
    } catch {
      if (request === currentRequest.current) setOffline(true)
    }
  }, [])
  useEffect(() => {
    let active = true
    let timer: number
    async function poll() {
      await refresh()
      if (active) timer = window.setTimeout(poll, 2500)
    }
    void poll()
    return () => {
      active = false
      currentRequest.current++
      window.clearTimeout(timer)
    }
  }, [refresh])

  const templates = trials?.templates ?? []
  const template = templates.find((t) => t.id === scenario) ?? templates[0]
  const profile = host?.scenario_models?.[template?.id ?? 'island'] ?? host
  const custom = template && template.id !== templates[0].id
  const runs = trials?.runs ?? []
  const running = runs.find((r) => r.running)
  const run = runs.find((r) => r.id === selected) ?? running ?? runs[0]
  const locked = !trials || trials.readonly || !!pending
  const blocked = locked || offline || busy || !!running
  async function send(action: Action, body: Record<string, unknown> = {}) {
    if (action === 'pause' || action === 'stop' ? locked : blocked) return
    if (
      action === 'start' &&
      run.name.startsWith('006') &&
      (Number(body.hours) || run.duration_hours || 0) > 24 &&
      !window.confirm(
        'Approve this extended local simulation? Check the time estimate and disk space before continuing.',
      )
    )
      return
    setPending(action)
    setError('')
    try {
      const path =
        action === 'create'
          ? ''
          : '/' +
            encodeURIComponent(run.id) +
            '/' +
            action +
            (action === 'start' && run.name.startsWith('006')
              ? '?approved=true&delay_ms=' +
                delay +
                '&hours=' +
                Number(body.hours ?? 0)
              : '')
      const response = await fetch('/api/trials' + path, {
        method: 'POST',
        headers: { 'X-Genesis': '1', 'Content-Type': 'application/json' },
        body: JSON.stringify(body),
        signal: AbortSignal.timeout(190000),
      })
      const result = await response.json()
      if (!response.ok)
        throw new Error(
          typeof result?.detail === 'string'
            ? result.detail
            : 'Trial command failed. Check your inputs.',
        )
      if (action === 'pause' || action === 'stop') setPausing(run.id)
      if (action === 'create') {
        setEditing(false)
        setSelected(result.id ?? result.run_id ?? '')
      }
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Trial command failed.')
    } finally {
      await refresh()
      setPending(undefined)
    }
  }

  function create(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    const name = String(form.get('name')).trim()
    if (!name) {
      setError('Give this trial a name.')
      return
    }
    const values = Object.fromEntries(
      fields.map(([key]) => [
        key,
        key === 'population' && template?.fixed_population
          ? template.population
          : Number(form.get(key)),
      ]),
    )
    void send('create', {
      name,
      ...values,
      ...(custom ? { template: template.id } : {}),
      ...(custom || form.has('storehouses')
        ? { storehouses: form.has('storehouses') }
        : {}),
      ...(custom || form.has('institutions')
        ? { institutions: form.has('institutions') }
        : {}),
      ...(form.has('describe') ? { decision_style: 'menu' } : {}),
    })
  }

  return (
    <section className="runner card" aria-label="Simulation trials">
      <div className="row">
        <h2>
          <FlaskConical /> Simulation trials
        </h2>
        {trials?.readonly ? (
          <span className="amber">Observation only</span>
        ) : (
          <button
            type="button"
            aria-expanded={editing}
            disabled={editing ? !!pending : blocked}
            onClick={() => {
              setStudy(false)
              setScenario('')
              setEditing(!editing)
              setError('')
            }}
          >
            {!editing && <Plus />}
            {editing ? 'Cancel' : 'New trial'}
          </button>
        )}
      </div>
      {offline && (
        <small className="amber">Cannot refresh trials. Reconnecting…</small>
      )}
      {trials && !run && !editing && (
        <small>New trials start paused with the saved model assignments.</small>
      )}
      {run && (
        <div className="runner-current">
          <select
            aria-label="Selected trial"
            disabled={!!pending || !!running}
            value={run.id}
            onChange={(e) => {
              setSelected(e.target.value)
              setError('')
            }}
          >
            {runs.map((r) => (
              <option key={r.id} value={r.id}>
                {r.name} · {r.id.slice(0, 8)} · {phase(r)}
              </option>
            ))}
          </select>
          <div className="runner-progress">
            <b className={run.running ? 'green' : ''}>{phase(run)}</b>
            <span
              title={
                run.duration_hours
                  ? 'Duration limit ' + run.duration_hours + ' hours'
                  : undefined
              }
            >
              Hour {run.tick}
            </span>
            <span
              title={
                run.max_decisions
                  ? 'Decision limit ' + run.max_decisions
                  : undefined
              }
            >
              {run.decisions} decisions
            </span>
          </div>
          {!trials?.readonly && (
            <div className="runner-actions">
              {run.running ? (
                <>
                  <button
                    disabled={locked || pausing === run.id}
                    onClick={() => send('pause')}
                  >
                    <Pause />
                    {pausing === run.id
                      ? 'Pausing…'
                      : run.name.startsWith('006')
                        ? 'Pause and save checkpoint'
                        : 'Pause trial'}
                  </button>
                  {run.name.startsWith('006') && (
                    <button
                      disabled={locked || pausing === run.id}
                      onClick={() => send('stop')}
                      title="Finish the active calls and return to the last committed checkpoint. Pending responses are reused on resume."
                    >
                      Stop at last checkpoint
                    </button>
                  )}
                </>
              ) : (
                <>
                  <button
                    disabled={blocked || run.finished || !ready}
                    onClick={() => send('step')}
                  >
                    <StepForward />
                    Step one hour
                  </button>
                  {run.name.startsWith('006') && (
                    <>
                      {[24, 720, 8760].map((hours, i) => (
                        <button
                          key={hours}
                          disabled={blocked || run.finished || !ready}
                          onClick={() => send('start', { hours })}
                        >
                          +1 {['day', 'month', 'year'][i]}
                        </button>
                      ))}
                      <label>
                        Speed
                        <select
                          value={delay}
                          onChange={(e) => setDelay(Number(e.target.value))}
                        >
                          <option value={0}>Maximum</option>
                          <option value={250}>4 h/s max</option>
                          <option value={1000}>1 h/s max</option>
                        </select>
                      </label>
                    </>
                  )}
                  <button
                    className="primary"
                    disabled={blocked || run.finished || !ready}
                    onClick={() => send('start')}
                  >
                    <Play />
                    {run.name.startsWith('006') && run.tick
                      ? 'Resume trial'
                      : 'Start trial'}
                  </button>
                </>
              )}
            </div>
          )}
        </div>
      )}
      {run && !ready && !run.running && !run.finished && !trials?.readonly && (
        <small>Start Ollama to run this trial.</small>
      )}
      {run?.error && <div role="alert">{run.error}</div>}
      {run?.running && !trials?.readonly && (
        <small>Pausing takes effect after the current hour completes.</small>
      )}
      {editing && !trials?.readonly && trials?.studies?.['002'] && (
        <>
          <div className="study-presets">
            <strong>Experiment Library</strong>
            <button aria-pressed={!study} onClick={() => setStudy(false)}>
              Island trial
            </button>
            <button aria-pressed={study} onClick={() => setStudy(true)}>
              International studies
            </button>
          </div>
          {study && (
            <Study
              templates={trials.studies}
              saved={host?.study_models}
              models={host?.models}
              refreshModels={refreshModels}
              blocked={blocked}
              create={(body) => void send('create', body)}
            />
          )}
        </>
      )}
      {editing && !study && !trials?.readonly && (
        <form onSubmit={create}>
          {template && (
            <label className="scenario-picker">
              Scenario
              <select
                disabled={!!pending}
                value={template.id}
                onChange={(event) => {
                  setScenario(event.target.value)
                  setError('')
                }}
              >
                {templates.map((t) => (
                  <option key={t.id} value={t.id}>
                    {t.name}
                  </option>
                ))}
              </select>
            </label>
          )}
          {template && profile && host?.scenarios && (
            <p>
              Saved default: {profile.default_model} ·{' '}
              {Object.keys(profile.assignments).length} agent overrides ·{' '}
              <a
                href="#model-assignments"
                onClick={() => editModels?.(template.id)}
              >
                Edit models
              </a>
            </p>
          )}
          <div key={template?.id}>
            <label className="optional-institution">
              <input
                type="checkbox"
                name="storehouses"
                defaultChecked={template?.storehouses}
              />{' '}
              Allow voluntary shared storehouses
            </label>
            <label className="optional-institution">
              <input
                type="checkbox"
                name="institutions"
                defaultChecked={template?.institutions}
              />{' '}
              Allow organizations and contracts
            </label>
            <div className="runner-fields">
              <label>
                Trial name
                <input
                  name="name"
                  required
                  maxLength={100}
                  defaultValue={custom ? template.name : 'The Island'}
                />
              </label>
              {fields.map(([key, label, value, min, max]) => (
                <label key={key}>
                  {label}
                  <input
                    name={key}
                    type="number"
                    required
                    min={min}
                    max={max}
                    defaultValue={template?.[key] ?? value}
                    disabled={
                      key === 'population' && template?.fixed_population
                    }
                  />
                </label>
              ))}
            </div>
            {template?.fixed_population && (
              <small className="scenario-fixed">
                This scenario has a fixed population of {template.population}.
              </small>
            )}
          </div>
          <label className="optional-institution">
            <input type="checkbox" name="describe" /> Describe available actions
          </label>
          <div className="row">
            <small>
              {ready
                ? 'Uses saved model assignments. The first limit reached ends the trial.'
                : 'Creates a paused trial using saved assignments. Start Ollama to run it.'}
            </small>
            <button type="submit" className="primary" disabled={blocked}>
              {pending === 'create' ? 'Creating…' : 'Create trial'}
            </button>
          </div>
        </form>
      )}
      {error && <div role="alert">{error}</div>}
    </section>
  )
}
