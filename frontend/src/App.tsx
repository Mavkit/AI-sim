import Inspector from './Inspector'
import Runner from './Runner'
import { useCallback, useEffect, useRef, useState } from 'react'
import {
  Activity,
  ArrowRight,
  Box,
  Check,
  CircleAlert,
  Cpu,
  Download,
  Gauge,
  Layers,
  MemoryStick,
  Play,
  Server,
  Sparkles,
  Trash2,
  Users,
} from 'lucide-react'
import {
  getStatus,
  send,
  type Command,
  type Params,
  type Status,
  type Benchmark,
} from './api'

function size(bytes: number | null) {
  if (!bytes) return 'Unknown'
  return bytes >= 2 ** 30
    ? (bytes / 2 ** 30).toFixed(1) + ' GiB'
    : Math.ceil(bytes / 2 ** 20) + ' MiB'
}
const percent = (ratio: number) => Math.round(ratio * 100) + '%'

function useManager() {
  const [host, setHost] = useState<Status>()
  const [offline, setOffline] = useState(false)
  const [pending, setPending] = useState(false)
  const [error, setError] = useState('')
  const version = useRef(0)
  const refresh = useCallback(async () => {
    const current = ++version.current
    try {
      const next = await getStatus()
      if (current === version.current) {
        setHost(next)
        setOffline(false)
      }
    } catch {
      if (current === version.current) setOffline(true)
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
      window.clearTimeout(timer)
    }
  }, [refresh])

  const busy = Boolean(
    offline || pending || host?.readonly || host?.active || host?.job?.busy,
  )
  async function act(
    command: Command,
    params: Params = {},
    confirmation?: string,
  ) {
    if (busy || (confirmation && !window.confirm(confirmation))) return
    setPending(true)
    setError('')
    try {
      await send(command, params)
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Could not complete request')
    } finally {
      await refresh()
      setPending(false)
    }
  }
  return { host, busy, act, error, offline }
}

type PanelProps = { host: Status } & Pick<
  ReturnType<typeof useManager>,
  'busy' | 'act'
>

function Machine({ host: h, busy, act }: PanelProps) {
  const used = h.ram ? Math.min(1, Math.max(0, 1 - h.available / h.ram)) : 0
  return (
    <section
      className="machine card"
      aria-label="Host hardware and inference service"
    >
      <div>
        <h2>
          <Cpu /> Host hardware
        </h2>
        <strong>{h.cpu}</strong>
        <small>
          GPU {h.gpu} · {h.os}
        </small>
      </div>
      <div>
        <h2>
          <MemoryStick />
          {h.apple_silicon ? 'Unified memory' : 'Memory'}
        </h2>
        <strong>
          {size(h.available)} available <small>of {size(h.ram)}</small>
        </strong>
        <div className="meter" title={percent(used) + ' in use'}>
          <div style={{ width: percent(used) }} />
        </div>
      </div>
      <div>
        <h2>
          <Server /> Ollama
        </h2>
        <div className="row">
          <strong className={h.running ? 'green' : 'amber'}>
            {h.running ? 'Running' : h.installed ? 'Stopped' : 'Not installed'}
          </strong>
          {!h.running &&
            (h.installed ? (
              <button disabled={busy} onClick={() => act('start')}>
                <Play />
                Start
              </button>
            ) : (
              <button
                disabled={busy}
                onClick={() =>
                  act(
                    'install',
                    {},
                    'Download and install Ollama on this Mac? This uses the network and changes your local system.',
                  )
                }
              >
                <Download />
                Install
              </button>
            ))}
        </div>
        <small>
          {h.running
            ? 'Local inference available'
            : 'Required to manage local models'}
        </small>
      </div>
    </section>
  )
}

function Scores({ data }: { data: Benchmark }) {
  const stats = [
    ['Tokens/s', data.tokens_per_second?.toFixed(1) ?? '—'],
    ['Latency', Math.round(data.latency_ms) + ' ms'],
    ['Memory', data.memory == null ? '—' : size(data.memory)],
    ['Reliability', percent(data.reliability)],
    ['Quality', percent(data.quality)],
  ]
  return (
    <dl>
      {stats.map(([label, value]) => (
        <div key={label}>
          <dt>{label}</dt>
          <dd>{value}</dd>
        </div>
      ))}
    </dl>
  )
}

function Library({ host: h, busy, act }: PanelProps) {
  const [tab, setTab] = useState<'catalog' | 'models'>(
    h.models.length ? 'models' : 'catalog',
  )
  return (
    <section className="library card" aria-label="Model library">
      <div className="tabs">
        <button
          aria-pressed={tab === 'models'}
          onClick={() => setTab('models')}
        >
          Installed <span>{h.models.length}</span>
        </button>
        <button
          aria-pressed={tab === 'catalog'}
          onClick={() => setTab('catalog')}
        >
          Catalog <span>{h.catalog.length}</span>
        </button>
      </div>
      {h[tab].map(({ name, size: bytes, required, safe }) => {
        const present = h.models.find((m) => m.name === name)
        const result = h.benchmarks[name]
        return (
          <article key={name}>
            <div className="row">
              <div className="model">
                <Box className="cube" />
                <div>
                  <strong>{name}</strong>
                  {h.recommended === name && (
                    <span className="recommended">
                      <Sparkles /> Recommended
                    </span>
                  )}
                  <small>
                    {size(present?.size ?? bytes)}{' '}
                    {present ? 'on disk' : 'estimated download'} ·{' '}
                    {size(present?.required ?? required)} RAM estimate
                  </small>
                  {!(present?.safe ?? safe) && (
                    <small className="amber">
                      Insufficient memory headroom
                    </small>
                  )}
                </div>
              </div>
              <div className="actions">
                {present ? (
                  <>
                    <button
                      disabled={busy || !h.running || !(present?.safe ?? safe)}
                      onClick={() => act('benchmark', { name })}
                    >
                      <Gauge />
                      Benchmark
                    </button>
                    <button
                      className="delete"
                      aria-label={'Delete ' + name}
                      title={'Delete ' + name}
                      disabled={busy || !h.running}
                      onClick={() =>
                        act(
                          'delete',
                          { name },
                          'Delete ' +
                            name +
                            ' from local storage? You will need to download it again to use it.',
                        )
                      }
                    >
                      <Trash2 />
                    </button>
                  </>
                ) : (
                  <button
                    disabled={busy || !h.running || !safe}
                    onClick={() =>
                      act(
                        'pull',
                        { name },
                        'Download ' +
                          name +
                          ' from Ollama? Estimated download size is ' +
                          size(bytes) +
                          '.',
                      )
                    }
                  >
                    <Download />
                    Download
                  </button>
                )}
              </div>
            </div>
            {result && <Scores data={result} />}
          </article>
        )
      })}
      {!h[tab].length && (
        <div className="empty">
          {tab === 'catalog' ? (
            'No catalog entries available.'
          ) : h.running ? (
            <>
              No local models yet.{' '}
              <button onClick={() => setTab('catalog')}>
                Browse catalog <ArrowRight />
              </button>
            </>
          ) : (
            'Start Ollama to inspect installed models.'
          )}
        </div>
      )}
      <footer>
        Reliability measures valid actions. Quality measures goals achieved. A
        dash indicates an unavailable measurement. Recommendations use local
        benchmarks when available and memory estimates otherwise.
      </footer>
    </section>
  )
}

function Assignment({ host: h, busy, act }: PanelProps) {
  const [agent, setAgent] = useState('')
  const [selection, setSelection] = useState('')
  const current = (agent && h.assignments[agent]) || h.default_model
  const selected = selection || current || h.recommended || ''
  const ready = (name: string) =>
    h.models.some((m) => m.name === name && m.safe)
  const assigned = new Set(
    h.agents.map((id) => h.assignments[id] || h.default_model),
  )
  const fits =
    h.models
      .filter((m) => assigned.has(m.name))
      .reduce((sum, m) => sum + m.required, 2 * 2 ** 30) <= h.available
  const canRun = assigned.size > 0 && [...assigned].every(ready)
  return (
    <section className="assign card">
      <h2>
        <Users />
        Model assignments
      </h2>
      <h3>New trials</h3>
      <small>
        Default model {h.default_model || 'unset'} · Overrides apply only to IDs
        in the new trial.
      </small>
      <label>
        Apply to
        <select
          value={agent}
          onChange={(e) => {
            setAgent(e.target.value)
            setSelection('')
          }}
        >
          <option value="">Entire experiment</option>
          {(h.assignment_slots ?? h.agents).map((id) => (
            <option value={id} key={id}>
              {id}
              {h.assignments[id] ? ' · ' + h.assignments[id] : ''}
            </option>
          ))}
        </select>
      </label>
      {!agent && (
        <small>
          Applying to the entire experiment clears all agent overrides.
        </small>
      )}
      <label>
        Local model
        <select value={selected} onChange={(e) => setSelection(e.target.value)}>
          <option value="">Choose an installed model</option>
          {selected && !h.models.some((m) => m.name === selected) && (
            <option value={selected} disabled>
              {selected} · unavailable
            </option>
          )}
          {h.models.map((m) => (
            <option value={m.name} disabled={!m.safe} key={m.name}>
              {m.name}
              {m.safe ? '' : ' · insufficient memory'}
            </option>
          ))}
        </select>
      </label>
      <button
        disabled={
          busy ||
          !h.running ||
          !ready(selected) ||
          (selected === current &&
            (Boolean(agent) || !Object.keys(h.assignments).length))
        }
        onClick={() =>
          act('assign', agent ? { name: selected, agent } : { name: selected })
        }
      >
        <Check />
        Apply model
      </button>
      <div className="launch">
        <h3>The Island</h3>
        <small>Quick start · {h.agents.length} agents</small>
        <button
          className="primary"
          disabled={busy || !h.running || !canRun || !fits}
          onClick={() => act('run')}
        >
          <Play />
          Run one hour
        </button>
        <small>
          {!canRun
            ? 'Assign available models to all agents to run.'
            : !fits
              ? 'Combined model memory exceeds available RAM with the system reserve.'
              : 'Launch a new simulation with saved assignments. Docker Compose starts PostgreSQL.'}
        </small>
      </div>
    </section>
  )
}

export default function App() {
  const { host, act, busy, error, offline } = useManager()
  const job = host?.job
  return (
    <>
      <header>
        <div className="row wrap">
          <div className="brand">
            <Layers />
            GENESIS <span>Observer</span>
          </div>
          <span className={'connection ' + (offline ? 'amber' : '')}>
            {offline ? 'Disconnected' : host ? 'Local host' : 'Connecting'}
          </span>
        </div>
      </header>
      <main className="wrap">
        <h1>Simulation laboratory</h1>
        <p>Manage trials, inspect agents and configure native inference.</p>
        {offline && (
          <div role="alert">
            Cannot reach the local API. Showing the last available state while
            reconnecting.
          </div>
        )}
        {error && (
          <div role="alert">
            <CircleAlert />
            {error}
          </div>
        )}
        {host && (
          <>
            <Runner busy={busy} ready={host.running} />
            <Inspector />
            <h2 style={{ marginTop: 32 }}>Model Manager</h2>
            <Machine {...{ host, busy, act }} />
            {job && (
              <section className="job card" role="status">
                <span>
                  <Activity />
                  {job.status}
                </span>
                {job.busy &&
                  (job.total > 0 ? (
                    <progress
                      aria-label="Job progress"
                      value={job.completed}
                      max={job.total}
                    />
                  ) : (
                    <progress aria-label="Job progress" />
                  ))}
                {job.error && <div role="alert">{job.error}</div>}
              </section>
            )}
            <div className="grid">
              <Library {...{ host, busy, act }} />
              <Assignment {...{ host, busy, act }} />
            </div>
          </>
        )}
        {!host && !offline && (
          <p role="status">Checking local hardware and models…</p>
        )}
      </main>
    </>
  )
}
