import Resident from './Resident'
import { useEffect, useMemo, useRef, useState } from 'react'
import { FastForward, Minus, Pause, Play, Plus, RotateCcw } from 'lucide-react'
import type { Snapshot } from './Inspector'
import './island.css'

type Turn = Snapshot['events'][number]
type Places = Record<string, string>
const centers: Record<string, [number, number]> = {
  forest: [287, 188],
  fields: [715, 188],
  beach: [283, 417],
  spring: [715, 417],
}
const colors = [
  '#fd6b51',
  '#7c65f3',
  '#ffbd33',
  '#22bea4',
  '#e65794',
  '#428dec',
]
const verbs: Record<string, string> = {
  move: 'Walking to',
  gather: 'Gathering',
  consume: 'Consuming',
  give: 'Giving',
  rest: 'Resting',
  say: 'Speaking to',
  offer: 'Offering',
  accept: 'Accepting',
  decline: 'Declining',
}

function caption(event: Turn, agents: Snapshot['state']['agents']) {
  const p = event.proposal!
  const target = p.target && (agents[p.target]?.name ?? p.target)
  return [
    verbs[p.action] ?? p.action.replaceAll('_', ' '),
    p.resource,
    p.requested && 'for ' + p.requested,
    p.action === 'give' && 'to',
    target,
  ]
    .filter(Boolean)
    .join(' ')
}

// Island actors take at most one turn per hour. The same turn can arrive
// first as a preview, then in a committed checkpoint.
function key(e: Turn) {
  return e.tick + '-' + e.actor
}
function usePreview(run: string, following: boolean, tick: number) {
  const [preview, setPreview] = useState<Turn[]>([])
  const [connected, setConnected] = useState(false)
  useEffect(() => {
    if (!following) return
    const controller = new AbortController()
    let timer: number
    let emptySince = 0
    async function poll() {
      let delay = 600
      try {
        const response = await fetch(
          '/api/runs/' + encodeURIComponent(run) + '/turns',
          {
            cache: 'no-store',
            signal: AbortSignal.any([
              controller.signal,
              AbortSignal.timeout(5000),
            ]),
          },
        )
        if (response.status === 404) return // Older manager with checkpoints only
        if (!response.ok) throw Error()
        const turns: Turn[] = await response.json()
        if (controller.signal.aborted) return
        setConnected(true)
        // Allow the checkpoint notification to arrive before discarding
        // a finished preview. Aborted rounds revert to saved locations.
        if (turns.length) emptySince = 0
        else if (!emptySince) emptySince = Date.now()
        if (turns.length || Date.now() - emptySince > 2500)
          setPreview((old) =>
            old.length === turns.length && old[0]?.tick === turns[0]?.tick
              ? old
              : turns,
          )
      } catch {
        if (controller.signal.aborted) return
        setConnected(false)
        setPreview([])
        delay = 5000
      }
      timer = window.setTimeout(poll, delay)
    }
    void poll()
    return () => {
      controller.abort()
      clearTimeout(timer)
    }
  }, [run, following])
  return {
    connected,
    pending: preview[0]?.tick === tick + 1 ? preview : undefined,
  }
}

function positions(places: Places) {
  const points: Record<string, { x: number; y: number; scale: number }> = {}
  for (const [site, [cx, cy]] of Object.entries(centers)) {
    const ids = Object.keys(places)
      .filter((id) => places[id] === site)
      .sort()
    const cols = Math.ceil(Math.sqrt(ids.length * 1.9))
    const rows = Math.ceil(ids.length / cols)
    const scale = Math.min(1, 280 / (cols * 46), 136 / (rows * 53))
    ids.forEach((id, i) => {
      const row = Math.floor(i / cols)
      const width = Math.min(cols, ids.length - row * cols)
      points[id] = {
        x: cx + ((i % cols) - (width - 1) / 2) * 46 * scale,
        y: cy + (row - (rows - 1) / 2) * 53 * scale,
        scale,
      }
    })
  }
  return points
}

export default function Island({
  snapshot,
  run,
  following,
  selected,
  choose,
}: {
  snapshot: Snapshot
  run: string
  following: boolean
  selected: string
  choose: (id: string) => void
}) {
  const { agents, sites, tick } = snapshot.state
  const { pending, connected } = usePreview(run, following, tick)
  const saved = useMemo(
    () =>
      snapshot.events.filter(
        (e) => e.outcome === 'accepted' && e.proposal && agents[e.actor],
      ),
    [snapshot],
  )
  const turns = useMemo(() => saved.concat(pending ?? []), [saved, pending])
  const [cursor, setCursor] = useState(() =>
    saved.length ? key(saved[saved.length - 1]) : '',
  )
  const [paused, setPaused] = useState(false)
  const [speed, setSpeed] = useState(1)
  const [zoom, setZoom] = useState(1)
  const [active, setActive] = useState(false)
  const [replay, setReplay] = useState(false)
  const viewport = useRef<HTMLDivElement>(null)
  const found = turns.findIndex((e) => key(e) === cursor)
  // A discarded preview or a cursor outside the 500-event window must
  // never rewind the whole island to the start of recorded history.
  const lost = Boolean(cursor) && found < 0
  const index = lost ? saved.length - 1 : found
  useEffect(() => {
    if (!lost) return
    setCursor(saved.length ? key(saved[saved.length - 1]) : '')
    setActive(false)
    setReplay(false)
  }, [lost, saved])
  const current = turns[index]
  const next = turns[index + 1] && key(turns[index + 1])
  const speech =
    current?.proposal?.action === 'say' ? current.proposal.message : null
  const duration =
    (speech ? Math.min(6500, 2000 + speech.length * 32) : 1500) / speed
  useEffect(() => {
    if (paused) return
    const timer = window.setTimeout(
      () => {
        if (next) {
          setCursor(next)
          setActive(true)
        } else {
          setActive(false)
          setReplay(false)
        }
      },
      active ? duration : 350,
    )
    return () => clearTimeout(timer)
  }, [paused, active, duration, cursor, next])
  // Reverse saved moves after the playhead, then apply visible provisional moves.
  const places: Places = Object.fromEntries(
    Object.entries(agents).map(([id, a]) => [id, a.location]),
  )
  for (let i = saved.length - 1; i > index; i--) {
    const e = saved[i]
    if (e.proposal?.action === 'move') places[e.actor] = e.location
  }
  for (let i = saved.length; i <= index; i++) {
    const e = turns[i]
    if (e.proposal?.action === 'move' && e.proposal.target)
      places[e.actor] = e.proposal.target
  }
  const points = positions(places)
  const focus = active && current ? current.actor : selected
  const point = points[focus]
  const action = active ? current?.proposal : null
  const ids = Object.keys(agents).sort()
  useEffect(() => {
    const el = viewport.current
    if (!el || !point) return
    el.scrollTo?.({
      left: (point.x / 1000) * el.scrollWidth - el.clientWidth / 2,
      top: (point.y / 580) * el.scrollHeight - el.clientHeight / 2,
      behavior: 'smooth',
    })
  }, [focus, point?.x, point?.y, zoom])
  return (
    <section className="island" aria-label="Island spectator">
      <div className="row">
        <h2>
          The Island · Hour{' '}
          {current && (active || paused)
            ? current.tick
            : (pending?.[0].tick ?? tick)}
        </h2>
        <small>
          {paused
            ? 'Viewer paused'
            : replay
              ? 'Replay'
              : !following
                ? 'Saved checkpoint'
                : pending
                  ? 'Live · unsaved turns'
                  : connected
                    ? 'Following latest'
                    : 'Checkpoint updates only'}
        </small>
        <div className="island-tools">
          <button
            aria-label={paused ? 'Play viewer' : 'Pause viewer'}
            onClick={() => setPaused(!paused)}
          >
            {paused ? <Play /> : <Pause />}
          </button>
          <button
            disabled={!turns.length}
            onClick={() => {
              setCursor('')
              setActive(false)
              setReplay(true)
              setPaused(false)
            }}
          >
            <RotateCcw />
            Replay
          </button>
          <button
            disabled={!turns.length}
            onClick={() => {
              setCursor(key(turns[turns.length - 1]))
              setPaused(false)
              setReplay(false)
              setActive(false)
            }}
          >
            <FastForward />
            Latest
          </button>
          <select
            aria-label="Playback speed"
            value={speed}
            onChange={(e) => setSpeed(+e.target.value)}
          >
            {[0.5, 1, 2, 4].map((n) => (
              <option key={n} value={n}>
                {n}×
              </option>
            ))}
          </select>
          <button
            aria-label="Zoom out"
            disabled={zoom <= 1}
            onClick={() => setZoom(zoom - 0.5)}
          >
            <Minus />
          </button>
          <button
            aria-label="Zoom in"
            disabled={zoom >= 3}
            onClick={() => setZoom(zoom + 0.5)}
          >
            <Plus />
          </button>
        </div>
      </div>
      <div className="island-window" ref={viewport}>
        <div
          className={paused ? 'island-art paused' : 'island-art'}
          style={{ width: zoom * 100 + '%', minWidth: 780 * zoom }}
        >
          {Object.entries(centers).map(([name, [x, y]]) => (
            <div
              key={name}
              className="island-site"
              style={{ left: x / 10 + '%', top: (y - 76) / 5.8 + '%' }}
            >
              <b>{name}</b> ·{' '}
              {Object.values(places).filter((p) => p === name).length}
              <span>
                {Object.entries(sites?.[name]?.stock ?? {})
                  .map(([item, n]) => n + ' ' + item)
                  .join(' · ')}
              </span>
            </div>
          ))}
          {ids.map((id, i) => {
            const pos = points[id]
            if (!pos) return null
            const performing = active && current?.actor === id
            const verb = performing ? action?.action : ''
            return (
              <button
                key={id}
                aria-label={agents[id].name + ' at ' + places[id]}
                aria-pressed={selected === id}
                title={agents[id].name}
                className={
                  'islander ' +
                  (performing ? 'acting ' : '') +
                  (action?.target === id ? 'recipient' : '')
                }
                onClick={() => choose(id)}
                style={{
                  left: pos.x / 10 + '%',
                  top: pos.y / 5.8 + '%',
                  transform: 'translate(-50%,-50%) scale(' + pos.scale + ')',
                  transitionDuration: active ? 1.2 / speed + 's' : '0s',
                  zIndex: performing ? 5 : selected === id ? 4 : 2,
                }}
              >
                <Resident i={i} color={colors[i % colors.length]} verb={verb} />
                <span>{agents[id].name}</span>
              </button>
            )
          })}
          {action && action.action !== 'move' && point && current && (
            <div
              className={'island-bubble' + (point.y < 165 ? ' below' : '')}
              style={{
                left: Math.max(16, Math.min(84, point.x / 10)) + '%',
                top: point.y / 5.8 + '%',
              }}
            >
              <b>
                {agents[focus]?.name} · {caption(current, agents)}
              </b>
              {speech && <div>“{speech}”</div>}
            </div>
          )}
        </div>
      </div>
      <div className="island-log">
        {active && current ? (
          <>
            <b>{agents[current.actor]?.name}</b> · {caption(current, agents)}{' '}
            {speech && '“' + speech + '”'}
          </>
        ) : (
          <>
            <b>{agents[selected].name}</b> · {places[selected]} ·{' '}
            {agents[selected].goal}
          </>
        )}
        <small>
          {index + 1} / {turns.length} accepted actions in recent history ·
          Stocks and profiles at saved hour {tick}. Viewer controls only affect
          playback.
        </small>
      </div>
    </section>
  )
}
