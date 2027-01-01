import Wildlife from './Wildlife'
import { useEffect, useMemo, useRef, useState } from 'react'
import {
  FastForward,
  Pause,
  Play,
  RotateCcw,
  Maximize,
  Minimize,
} from 'lucide-react'
import type { Snapshot } from './Inspector'
import { colors } from './Archipelago'
import Resident from './Resident'
import { wildActions, boatPoint, frames, layout, scene } from './worldPlayback'
import './island.css'
import './world.css'

function activity(event: Snapshot['events'][number]) {
  if (event.outcome === 'rough_seas')
    return 'Rough seas · no catch · injury ' + (event.injury ?? 0)
  if (event.outcome === 'escaped_boar')
    return 'Boar escaped · injury ' + (event.injury ?? 0)
  const q = event.proposal!
  const verbs: Record<string, string> = {
    fish: 'Caught',
    hunt: 'Hunted',
    tame: 'Tamed',
    tend: 'Tended',
    plant: 'Planted',
    reap: 'Harvested',
    collect: 'Collected',
  }
  return verbs[q.action] + ' ' + q.target?.replaceAll('_', ' ')
}

function Boat({ color }: { color: string }) {
  return (
    <svg viewBox="0 0 48 48" aria-hidden="true" className="sailboat">
      <ellipse cx="24" cy="42" rx="24" ry="4" fill="#cefffb" />
      <path d="M24 35V3" stroke="#483627" strokeWidth="3" />
      <path d="M21 5L4 30H21Z" fill="ivory" />
      <path d="M27 8L44 30H27Z" fill={color} />
      <path
        d="M2 33H46L39 42H10Z"
        fill="#9d5530"
        stroke="#482f25"
        strokeWidth="2"
      />
    </svg>
  )
}
type Props = {
  snapshot: Snapshot
  following: boolean
  selected: string
  choose: (id: string) => void
}

export default function WorldViewer({
  snapshot,
  following,
  selected,
  choose,
}: Props) {
  const [frozen, freeze] = useState<Snapshot>()
  const data = frozen ?? snapshot
  const { agents, atlas, tick } = data.state
  const a = atlas!
  const world = useMemo(() => layout(a), [a])
  const list = useMemo(() => frames(data), [data])
  const [cursor, seek] = useState({ tick, key: '' })
  const [speed, setSpeed] = useState(1)
  const [replay, setReplay] = useState(false)
  const [zoom, focus] = useState('')
  const [showWildlife, setShowWildlife] = useState(true)
  const ecology = a.ecology
  const wildSites = Object.entries(ecology?.sites ?? {}).filter(
    ([id]) => !zoom || ecology?.zones[id] === zoom,
  )
  const viewer = useRef<HTMLElement>(null)
  const [expanded, expand] = useState(false)
  useEffect(() => {
    const sync = () => expand(document.fullscreenElement === viewer.current)
    const escape = (event: KeyboardEvent) => {
      if (event.key === 'Escape') expand(false)
    }
    document.addEventListener('fullscreenchange', sync)
    document.addEventListener('keydown', escape)
    return () => {
      document.removeEventListener('fullscreenchange', sync)
      document.removeEventListener('keydown', escape)
    }
  }, [])
  async function toggleScreen() {
    if (document.fullscreenElement === viewer.current) {
      await document.exitFullscreen()
    } else if (expanded) expand(false)
    else if (viewer.current && document.fullscreenEnabled) {
      try {
        await viewer.current.requestFullscreen()
      } catch {
        expand(true)
      }
    } else expand(true)
  }
  useEffect(() => {
    if (new URLSearchParams(window.location.search).get('watch'))
      viewer.current?.scrollIntoView?.({ block: 'start' })
  }, [])
  const viewport = useRef<HTMLDivElement>(null)
  const camera = world.islands.find((isle) => isle.group === zoom)
  const groups = Object.keys(a.homes).sort()
  const name = (id: string) =>
    agents[id] ? agents[id].name + ' · ' + a.origins[id] : id
  const label = (site: string) =>
    world.islands.find((i) => i.coast === site)?.group ?? site
  const found = cursor.key ? list.findIndex((f) => f.key === cursor.key) : -1
  // The rolling event window may drop a paused frame. Resume from the
  // next available hour without replaying older events twice.
  const index =
    found >= 0 ? found : list.filter((f) => f.tick <= cursor.tick).length - 1
  const current = list[found]
  const next = list[index + 1]
  const hour = current?.tick ?? Math.min(tick, cursor.tick)
  const e = current?.events[0]
  const action = e?.proposal?.action
  const speech = action === 'say' ? e?.proposal?.message : null
  const delay =
    (speech
      ? Math.min(7000, 2400 + speech.length * 30)
      : current
        ? 1550
        : 300) / speed
  // Keep the current animation clock independent of later checkpoints.
  const targetTick = next?.tick ?? tick
  useEffect(() => {
    if (frozen) return
    if (!next && !cursor.key && cursor.tick === targetTick && !replay) return
    const timer = setTimeout(() => {
      if (next) seek({ tick: next.tick, key: next.key })
      else {
        seek({ tick: targetTick, key: '' })
        setReplay(false)
      }
    }, delay)
    return () => clearTimeout(timer)
  }, [next?.key, delay, cursor, targetTick, frozen, replay])
  useEffect(() => {
    const el = viewport.current
    if (!el) return
    el.scrollTo?.({
      left: camera
        ? (camera.x / world.width) * el.scrollWidth - el.clientWidth / 2
        : 0,
      top: camera
        ? (camera.y / world.height) * el.scrollHeight - el.clientHeight / 2
        : 0,
    })
  }, [zoom, world.width, world.height, expanded])
  const { locations, trips, homes } = scene(data, list, index, hour)
  const duration =
    (a.rules?.distance ?? 8) * (a.rules?.climate === 'rough' ? 2 : 1)
  const points: Record<string, { x: number; y: number; size: number }> = {}
  for (const [site, p] of Object.entries(world.sites)) {
    const ids = Object.keys(locations)
      .filter((k) => locations[k] === site)
      .sort()
    const cols = Math.ceil(Math.sqrt(ids.length * 1.6))
    const rows = Math.ceil(ids.length / cols)
    const size = Math.min(28, 95 / cols, 58 / rows)
    ids.forEach((id, i) => {
      const row = Math.floor(i / cols)
      points[id] = {
        x:
          p.x +
          ((i % cols) - (Math.min(cols, ids.length - row * cols) - 1) / 2) *
            size,
        y: p.y + (row - (rows - 1) / 2) * size,
        size,
      }
    })
  }
  const passages = Object.entries(trips)
  for (const [id, trip] of passages) {
    const from = world.islands.find((i) => i.coast === trip.origin)
    const to = world.islands.find((i) => i.coast === trip.destination)
    if (!from || !to) continue
    const point = boatPoint(from, to, 1 - (trip.arrival - hour) / duration)
    const peers = passages.filter(
      ([, p]) =>
        p.origin === trip.origin &&
        p.destination === trip.destination &&
        p.arrival === trip.arrival,
    )
    const lane = peers.findIndex(([k]) => k === id) - (peers.length - 1) / 2
    const gap = Math.min(27, 110 / peers.length)
    if (from.y === to.y) point.y += gap * lane
    else point.x += gap * lane
    points[id] = { ...point, size: 35 }
  }
  const percent = (x: number, y: number) => ({
    left: (x / world.width) * 100 + '%',
    top: (y / world.height) * 100 + '%',
  })
  const speaker = e && points[e.actor]
  const siteName = (site: string) => {
    if (!site || !world.sites[site]) return site ?? 'Outside this frame'
    return (
      site.split('_')[0] + ' on island ' + label('beach_' + site.split('_')[1])
    )
  }
  const paused = Boolean(frozen)
  const recent = list
    .slice(0, index + 1)
    .flatMap((f) => f.events)
    .filter((t) =>
      ['say', 'travel', 'arrival', 'settle', ...wildActions].includes(
        t.proposal!.action,
      ),
    )
    .reverse()
    .slice(0, 12)
  return (
    <section
      ref={viewer}
      className={expanded ? 'island world expanded' : 'island world'}
      aria-label="World spectator"
    >
      <div className="row">
        <h2>Shared world · Hour {hour}</h2>
        <small>
          {paused
            ? 'Viewer paused'
            : replay
              ? 'Replay'
              : following
                ? 'Following checkpoints'
                : 'Saved checkpoint'}{' '}
          · {passages.length} at sea
        </small>
        <div className="island-tools">
          <button
            onClick={toggleScreen}
            aria-label={expanded ? 'Exit full screen' : 'Full screen'}
            title={expanded ? 'Exit full screen' : 'Full screen'}
          >
            {expanded ? <Minimize /> : <Maximize />}
          </button>
          <select
            aria-label="World camera"
            value={zoom}
            onChange={(ev) => focus(ev.target.value)}
          >
            <option value="">All islands</option>
            {groups.map((g) => (
              <option value={g} key={g}>
                Island {g}
              </option>
            ))}
          </select>
          <button
            aria-label={paused ? 'Play viewer' : 'Pause viewer'}
            onClick={() => freeze(paused ? undefined : snapshot)}
          >
            {paused ? <Play /> : <Pause />}
          </button>
          <button
            disabled={!list.length}
            onClick={() => {
              freeze(undefined)
              setReplay(true)
              seek({ tick: list[0].tick - 1, key: '' })
            }}
          >
            <RotateCcw />
            Replay
          </button>
          <button
            onClick={() => {
              freeze(undefined)
              seek({ tick: snapshot.state.tick, key: '' })
              setReplay(false)
            }}
          >
            <FastForward />
            Latest
          </button>
          <select
            aria-label="Playback speed"
            value={speed}
            onChange={(event) => setSpeed(+event.target.value)}
          >
            {[0.5, 1, 2, 4].map((n) => (
              <option key={n} value={n}>
                {n}×
              </option>
            ))}
          </select>
        </div>
      </div>
      {ecology && (
        <div className="wild-strip">
          <button
            aria-pressed={showWildlife}
            onClick={() => setShowWildlife(!showWildlife)}
          >
            Wildlife {showWildlife ? 'on' : 'off'}
          </button>
          <strong>
            {zoom ? 'Island ' + zoom : 'All islands'} · {ecology.season}
          </strong>
          {['boar', 'deer', 'rabbit', 'fish', 'crab', 'bird'].map((kind) => (
            <span key={kind}>
              {kind}{' '}
              <b>
                {wildSites.reduce(
                  (n, [, site]) => n + (site.stock[kind] ?? 0),
                  0,
                )}
              </b>
            </span>
          ))}
          <small>
            H{tick} · One animal represents a local population.{' '}
            {tick <= 24
              ? 'Boar hunts carry injury risk from hour 25.'
              : 'Boar hunts can cause injury.'}
          </small>
        </div>
      )}
      <div className="island-window" ref={viewport}>
        <div
          className={'world-sea island-art' + (paused ? ' paused' : '')}
          style={{
            aspectRatio: world.width + '/' + world.height,
            width: camera
              ? 'min(' +
                (world.width / 465) * 100 +
                '%, ' +
                (world.width / 310) * 72 +
                'vh)'
              : '100%',
            minWidth: camera ? world.width * 1.25 : Math.min(900, world.width),
          }}
        >
          {world.islands.map((isle, i) => {
            const count = Object.values(locations).filter(
              (s) => world.sites[s] && s.endsWith(isle.coast.slice(5)),
            ).length
            return (
              <div
                className="world-land"
                key={isle.coast}
                style={{
                  ...percent(isle.x, isle.y),
                  width: (360 / world.width) * 100 + '%',
                }}
              >
                <img
                  src="/archipelago.svg"
                  alt=""
                  style={{
                    filter:
                      'hue-rotate(' +
                      [0, 16, -13, 7, -6, 24, -20, 11][i] +
                      'deg)',
                  }}
                />
                {ecology && showWildlife && (
                  <Wildlife
                    ecology={ecology}
                    coast={isle.coast}
                    group={isle.group}
                    phase={i}
                    storm={a.survival?.weather[isle.coast.slice(6)] === 'storm'}
                  />
                )}
                <button
                  className="world-title"
                  aria-label={'Zoom to island ' + isle.group}
                  onClick={() => focus(zoom === isle.group ? '' : isle.group)}
                >
                  <i
                    style={{ background: colors[groups.indexOf(isle.group)] }}
                  />{' '}
                  Island {isle.group} · {count}
                </button>
                {camera && (
                  <div className="terrain-key">
                    Forest · Mountain · Fields
                    <br />
                    Lake · Beach · River
                  </div>
                )}
              </div>
            )
          })}
          {Object.entries(world.sites).map(
            ([site, p]) =>
              Object.values(homes).includes(site) && (
                <div
                  key={site}
                  title={'Settlement at ' + site}
                  className="world-home"
                  style={percent(p.x + 33, p.y - 21)}
                >
                  <svg viewBox="0 0 32 32">
                    <path d="M5 13h22v16H5" fill="#ffe3b4" />
                    <path d="M12 29V18h8v11" fill="#855028" />
                    <path d="M0 14L16 1l16 13Z" fill="#b43d29" />
                  </svg>
                </div>
              ),
          )}
          {Object.keys(agents)
            .sort()
            .map((id, i) => {
              const p = points[id]
              if (!p) return null
              const trip = trips[id]
              const color = colors[groups.indexOf(a.origins[id])]
              const verb = current?.events.find((t) => t.actor === id)?.proposal
                ?.action
              const place = trip
                ? 'at sea from ' +
                  label(trip.origin) +
                  ' to ' +
                  label(trip.destination)
                : 'at ' + locations[id]
              return (
                <button
                  key={id}
                  title={name(id) + ' ' + place}
                  aria-label={name(id) + ' ' + place}
                  aria-pressed={selected === id}
                  onClick={() => choose(id)}
                  className={
                    'islander ' +
                    (verb ? 'acting ' : '') +
                    (e?.proposal?.target === id ? 'recipient' : '')
                  }
                  style={{
                    ...percent(p.x, p.y),
                    width: (p.size / world.width) * 100 + '%',
                    height: (p.size / world.height) * 100 + '%',
                    transform: 'translate(-50%,-50%)',
                    transitionDuration:
                      ((replay && !current) ||
                      verb === 'travel' ||
                      verb === 'arrival'
                        ? 0
                        : 1.25 / speed) + 's',
                    zIndex: verb ? 5 : selected === id ? 4 : 2,
                  }}
                >
                  {trip ? (
                    <Boat color={color} />
                  ) : (
                    <Resident i={i} color={color} verb={verb} />
                  )}
                  <span>{name(id)}</span>
                </button>
              )
            })}
          {current?.events.map((event) => {
            const q = event.proposal,
              pos = points[event.actor]
            if (!pos || !q || !wildActions.includes(q.action)) return null
            return (
              <div
                className="wild-action"
                key={event.actor}
                style={percent(pos.x, pos.y)}
              >
                {agents[event.actor].name} · {activity(event)}
              </div>
            )
          })}
          {speech && speaker && e && (
            <div
              className={'world-speech' + (speaker.y < 125 ? ' below' : '')}
              style={{
                ...percent(
                  Math.min(world.width - 152, Math.max(152, speaker.x)),
                  speaker.y,
                ),
                marginTop:
                  (((speaker.y < 125 ? 1 : -1) * speaker.size) / world.width) *
                    50 +
                  '%',
              }}
            >
              <b>
                {name(e.actor)} →{' '}
                {(e.audience ?? [e.proposal!.target!]).map(name).join(', ')}
              </b>
              <div>“{speech}”</div>
            </div>
          )}
        </div>
      </div>
      <div className="island-log">
        <b>{name(selected)}</b> ·{' '}
        {trips[selected]
          ? 'Sailing to island ' +
            label(trips[selected].destination) +
            ' · due hour ' +
            trips[selected].arrival
          : siteName(locations[selected])}
        <small>
          {hour < tick && <>Saved hour {tick} · </>}
          Shirts show origin. Select an island title to zoom or a person to
          inspect. Playback only affects this view.
        </small>
        <div
          className="world-news"
          aria-label="Recent conversations and crossings"
        >
          {recent.map((t) => (
            <button
              key={[t.tick, t.actor, t.proposal!.action].join('-')}
              onClick={() => choose(t.actor)}
            >
              <small>H{t.tick}</small>
              <b>{name(t.actor)}</b>
              {t.proposal!.action === 'say'
                ? ' → ' +
                  name(t.proposal!.target!) +
                  ' “' +
                  t.proposal!.message +
                  '”'
                : t.proposal!.action === 'travel'
                  ? 'Departed island ' +
                    label(t.location) +
                    ' heading ' +
                    t.proposal!.target
                  : t.proposal!.action === 'arrival'
                    ? 'Landed on island ' + label(t.location)
                    : t.proposal!.action === 'settle'
                      ? 'Settled at ' + t.location
                      : activity(t)}
            </button>
          ))}
        </div>
      </div>
    </section>
  )
}
