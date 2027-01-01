import './library.css'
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
      if (command === 'pull') {
        const verified = await send('preview', params)
        if (
          !window.confirm(
            (verified.storage_only
              ? 'Storage only. Current free memory is insufficient for inference. '
              : '') +
              'Download ' +
              params.name +
              ' (' +
              size(verified.size) +
              ') from Ollama? Verify the license before use.\nManifest ' +
              verified.digest,
          )
        )
          return
        params = { ...params, digest: verified.digest }
      }
      await send(command, params)
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Could not complete request')
    } finally {
      await refresh()
      setPending(false)
    }
  }
  return { host, busy, act, error, offline, refresh }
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
        <small>
          Swap {h.swap_used === 0 ? '0 B' : size(h.swap_used ?? null)} ·
          Pressure{' '}
          {h.pressure === 1
            ? 'normal'
            : h.pressure === 2
              ? 'warning'
              : h.pressure === 4
                ? 'critical'
                : 'unknown'}
        </small>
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
  if (data.trials)
    stats.push(
      ['Trials', String(data.trials)],
      ['Failures', String(data.failures ?? '—')],
      ['Accepted', data.accepted == null ? '—' : percent(data.accepted)],
      ['Load', data.load_ms == null ? '—' : Math.round(data.load_ms) + ' ms'],
      [
        'First token',
        data.ttft_ms == null ? '—' : Math.round(data.ttft_ms) + ' ms',
      ],
      ['Prompt tok/s', data.prompt_tokens_per_second?.toFixed(1) ?? '—'],
      [
        'Top action',
        data.most_frequent_action_share == null
          ? '—'
          : percent(data.most_frequent_action_share),
      ],
      ...Object.entries(data.probes ?? {}).map(([name, value]) => [
        name,
        percent(value),
      ]),
    )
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

const munin = 'munin-ministral3:8b'
function Details({ host: h, name }: { host: Status; name: string }) {
  const card = h.registry?.[name]
  const local = h.models.find((m) => m.name === name)
  if (!card && !local) return null
  return (
    <details>
      <summary>Model record</summary>
      {local && (
        <>
          <small>
            Ollama reports{' '}
            {[local.architecture, local.parameters, local.quantization]
              .filter(Boolean)
              .join(' · ') || 'no architecture details'}
          </small>
          <small>Local digest {local.digest ?? 'unavailable'}</small>
        </>
      )}
      {card && (
        <>
          <small>
            <a href={String(card.source)} target="_blank" rel="noreferrer">
              Reference metadata
            </a>{' '}
            ·{' '}
            {name === munin
              ? 'Source checkpoint only'
              : !local
                ? 'Ollama registry'
                : card.version === local.digest
                  ? 'Manifest matches installed model'
                  : 'Reference differs from local version'}
          </small>
          <dl className="facts">
            {Object.entries(card)
              .filter(([key]) => key !== 'source' && key !== 'size')
              .map(([key, value]) => (
                <div key={key}>
                  <dt>{key}</dt>
                  <dd>{value ?? 'Unknown'}</dd>
                </div>
              ))}
          </dl>
        </>
      )}
    </details>
  )
}

function Library({ host: h, busy, act }: PanelProps) {
  const [query, setQuery] = useState('')
  const [profile, setProfile] = useState('balanced')
  const [limit, setLimit] = useState(String(h.disk_limit ?? ''))
  const [custom, setCustom] = useState('')
  const [file, setFile] = useState('')
  const recommended = h.recommendations
    ? h.recommendations[profile]
    : h.recommended
  const [tab, setTab] = useState<'catalog' | 'models'>(
    h.models.length ? 'models' : 'catalog',
  )
  const visible = h[tab].filter(({ name }) =>
    [name, ...Object.values(h.registry?.[name] ?? {})]
      .join(' ')
      .toLowerCase()
      .includes(query.trim().toLowerCase()),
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
      <div className="controls">
        <div className="row">
          <label>
            Search models
            <input
              type="search"
              value={query}
              placeholder="Name, developer or lineage"
              onChange={(e) => setQuery(e.target.value)}
            />
          </label>
          <label>
            Recommendation profile
            <select
              value={profile}
              onChange={(e) => setProfile(e.target.value)}
            >
              <option value="performance">Performance</option>
              <option value="balanced">Balanced</option>
              <option value="intelligence">Intelligence</option>
            </select>
          </label>
        </div>
        <small>
          {recommended
            ? 'Recommended for this Mac · ' + recommended
            : 'No eligible benchmark results yet.'}
        </small>
        <small>
          Local model sizes{' '}
          {h.disk_used === 0 ? '0 B' : size(h.disk_used ?? null)} ·{' '}
          {size(h.disk_free ?? null)} free ·{' '}
          {h.disk_limit ? h.disk_limit + ' GiB limit' : 'No disk limit'}
        </small>
        <details>
          <summary>Storage, custom downloads and GGUF imports</summary>
          <form
            className="row"
            onSubmit={(e) => {
              e.preventDefault()
              void act('budget', { disk_limit: limit ? Number(limit) : null })
            }}
          >
            <label>
              Model disk limit in GiB
              <input
                placeholder="No limit"
                type="number"
                min={1}
                max={100000}
                value={limit}
                onChange={(e) => setLimit(e.target.value)}
              />
            </label>
            <button disabled={busy}>Save limit</button>
          </form>
          <div className="row">
            <label>
              Model identifier
              <input
                placeholder="publisher/model:tag"
                maxLength={100}
                value={custom}
                onChange={(e) => setCustom(e.target.value)}
              />
            </label>
            <button
              disabled={busy || !h.running || !custom.trim()}
              onClick={() => act('pull', { name: custom.trim() })}
            >
              Check registry
            </button>
          </div>
          <small>
            Find tags in the{' '}
            <a
              href="https://ollama.com/search"
              target="_blank"
              rel="noreferrer"
            >
              Ollama library
            </a>
            . Checking a tag sends its name to Ollama. Only local weights are
            eligible.
          </small>
          <div className="row">
            <label>
              Or create the tag above from a Modelfile
              <textarea
                rows={3}
                maxLength={16384}
                placeholder={'FROM my-model.gguf\nPARAMETER temperature 0.7'}
                value={file}
                onChange={(e) => setFile(e.target.value)}
              />
            </label>
          </div>
          <small>
            Use an installed model or a GGUF filename in .genesis/imports.
            Supported directives are listed in docs/models.md.
          </small>
          <div className="row">
            <button
              disabled={busy || !h.running || !custom.trim() || !file.trim()}
              onClick={() =>
                act(
                  'import',
                  { name: custom.trim(), modelfile: file },
                  'Create ' +
                    custom +
                    ' from this local Modelfile? Only import trusted files.',
                )
              }
            >
              Import locally
            </button>
          </div>
        </details>
        {tab === 'catalog' &&
          h.registry?.[munin] &&
          (!query ||
            'munin-ministral3:8b danish foundation models denmark'.includes(
              query.toLowerCase(),
            )) && (
            <>
              <small className="amber">
                {munin} · Requires a verified local conversion. No substitute
                will be downloaded.
              </small>
              <Details host={h} name={munin} />
            </>
          )}
      </div>
      {visible.map(({ name, size: bytes, required, safe }) => {
        const present = h.models.find((m) => m.name === name)
        const result = h.benchmarks[name]
        return (
          <article key={name}>
            <div className="row">
              <div className="model">
                <Box className="cube" />
                <div>
                  <strong>{name}</strong>
                  {recommended === name && (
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
                      Insufficient memory headroom for inference. Use custom
                      download to store on disk only.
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
                    onClick={() => act('pull', { name })}
                  >
                    <Download />
                    Download
                  </button>
                )}
              </div>
            </div>
            <Details host={h} name={name} />
            {name === munin &&
              present?.digest &&
              (h.verified_munin_digest === present.digest ? (
                <small>Origin attested by researcher</small>
              ) : (
                <button
                  disabled={busy}
                  onClick={() =>
                    act(
                      'verify',
                      { name, digest: present.digest },
                      'Have you verified the provenance, tokenizer, chat template and text outputs of this local conversion against danish-foundation-models/munin-ministral3-8B? Confirm only after manual verification. Digest ' +
                        present.digest,
                    )
                  }
                >
                  Attest Munin provenance
                </button>
              ))}
            {result &&
              (result.digest === present?.digest ? (
                <Scores data={result} />
              ) : (
                <small className="amber">
                  Benchmark revision differs or is unknown. Run a new benchmark.
                </small>
              ))}
          </article>
        )
      })}
      {query && !visible.length && (
        <div className="empty">
          No matching {tab === 'catalog' ? 'downloadable' : 'installed'} models.
        </div>
      )}
      {!query && !h[tab].length && (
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
        dash indicates an unavailable measurement. Recommendations require local
        benchmark success, a matching version and sufficient estimated RAM.
      </footer>
    </section>
  )
}

function Assignment({
  host: h,
  busy,
  act,
  scenario,
  change,
}: PanelProps & { scenario: string; change: (id: string) => void }) {
  const profile = h.scenario_models?.[scenario] ?? h
  const slots = (h.assignment_slots ?? h.agents).slice(
    0,
    scenario === 'island' ? undefined : h.scenarios?.[scenario].population,
  )
  const [group, setGroup] = useState<string[]>([])
  const [agent, setAgent] = useState('')
  const [selection, setSelection] = useState('')
  const current = (agent && profile.assignments[agent]) || profile.default_model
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
    <section className="assign card" id="model-assignments">
      <h2>
        <Users />
        Model assignments
      </h2>
      {h.scenarios && (
        <label>
          Experiment
          <select value={scenario} onChange={(e) => change(e.target.value)}>
            {Object.entries(h.scenarios).map(([key, s]) => (
              <option key={key} value={key}>
                {s.name}
              </option>
            ))}
          </select>
        </label>
      )}
      <small>
        Saved default model {profile.default_model || 'unset'} · Overrides apply
        only to IDs in the new trial.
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
          <option value="group">Selected agents</option>
          {slots.map((id) => (
            <option value={id} key={id}>
              {id}
              {profile.assignments[id] ? ' · ' + profile.assignments[id] : ''}
            </option>
          ))}
        </select>
      </label>
      {agent === 'group' && (
        <div className="group">
          {slots.map((id) => (
            <label key={id}>
              <input
                type="checkbox"
                checked={group.includes(id)}
                onChange={(e) =>
                  setGroup(
                    e.target.checked
                      ? [...group, id]
                      : group.filter((i) => i !== id),
                  )
                }
              />
              {id}
            </label>
          ))}
        </div>
      )}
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
          (agent === 'group'
            ? !group.length
            : selected === current &&
              (Boolean(agent) || !Object.keys(profile.assignments).length))
        }
        onClick={() =>
          act('assign', {
            name: selected,
            ...(agent === 'group'
              ? { agents: group }
              : { agent: agent || undefined }),
            template: scenario === 'island' ? undefined : scenario,
          })
        }
      >
        <Check />
        Apply model
      </button>
      <div className="launch">
        <h3>The Island</h3>
        <small>Quick start · {h.agents.length} agents · Island settings</small>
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
  const { host, act, busy, error, offline, refresh } = useManager()
  const [scenario, setScenario] = useState('island')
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
            <Runner
              busy={busy}
              ready={host.running}
              host={host}
              editModels={setScenario}
              refreshModels={refresh}
            />
            <Inspector />
            <h2 style={{ marginTop: 32 }}>Model Manager</h2>
            <Machine {...{ host, busy, act }} />
            {(
              [
                ['002', host.study_checks],
                ['002B', host.granite_checks],
                ['002C', host.gemma_checks],
              ] as const
            ).map(
              ([id, checks]) =>
                checks && (
                  <details key={id} className="card study-checks">
                    <summary>
                      Experiment {id} ·{' '}
                      {checks.filter((r) => !r.problem).length} of{' '}
                      {checks.length} versions benchmarked
                    </summary>
                    <p>
                      Estimated free memory for one 4,096-token session from a
                      cold start, including 2 GiB for the system. Running models
                      can reduce available memory.
                    </p>
                    {checks.map(({ name, problem, required, fits }) => (
                      <div key={name}>
                        <strong>{name}</strong>
                        <span>{problem ?? 'Benchmark verified'}</span>
                        <small>
                          {required === null
                            ? 'Size pending conversion'
                            : size(required) +
                              ' · ' +
                              (fits === null
                                ? 'Telemetry unavailable'
                                : fits
                                  ? 'Fits now'
                                  : 'Wait for headroom')}
                        </small>
                      </div>
                    ))}
                    <p>
                      Individual simulations and a mixed smoke test still
                      require separate verification.
                    </p>
                  </details>
                ),
            )}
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
              <Assignment
                key={scenario}
                {...{ host, busy, act, scenario }}
                change={setScenario}
              />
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
