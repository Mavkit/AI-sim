import type { Snapshot } from './Inspector'
import type { Atlas } from './Archipelago'

export const wildActions = [
  'fish',
  'hunt',
  'tame',
  'tend',
  'plant',
  'reap',
  'collect',
]
type Turn = Snapshot['events'][number]
export type Frame = { tick: number; events: Turn[]; key: string }
type Point = { x: number; y: number }
export type Passage = NonNullable<Atlas['passages']>[string]
const terrain: Record<string, Point> = {
  forest: { x: -100, y: -36 },
  mountain: { x: 0, y: -57 },
  fields: { x: 96, y: -37 },
  lake: { x: -102, y: 26 },
  beach: { x: 0, y: 63 },
  river: { x: 95, y: 24 },
}

export function layout(atlas: Atlas) {
  const n = atlas.coasts.length
  const columns = Math.ceil(n / 2)
  const rows = n === 2 ? 1 : 2
  const width = (rows === 1 ? 2 : columns) * 424
  const height = rows * 310
  const islands = atlas.coasts.map((coast, i) => {
    const bottom = rows === 2 && i >= columns
    const offset = bottom ? n - 1 - i + (n % 2) / 2 : i
    const group = Object.keys(atlas.homes).find(
      (g) => atlas.homes[g] === coast,
    )!
    return { coast, group, x: 212 + 424 * offset, y: 169 + (bottom ? 310 : 0) }
  })
  const sites: Record<string, Point> = {}
  for (const island of islands) {
    for (const [type, p] of Object.entries(terrain)) {
      sites[type + island.coast.slice(5)] = {
        x: island.x + p.x,
        y: island.y + p.y,
      }
    }
  }
  return { width, height, islands, sites }
}

// Simultaneous movement is shown together. Separate speech and arrivals
// preserve event order even when a traveller acts in the arrival hour.
export function frames(snapshot: Snapshot) {
  const list: Frame[] = []
  for (const e of snapshot.events) {
    if (
      (e.outcome !== 'accepted' &&
        e.outcome !== 'escaped_boar' &&
        e.outcome !== 'rough_seas') ||
      !e.proposal ||
      !snapshot.state.agents[e.actor]
    )
      continue
    const action = e.proposal.action
    if (
      ![
        'say',
        'move',
        'travel',
        'arrival',
        'death',
        'parent',
        ...wildActions,
        'settle',
      ].includes(action)
    )
      continue
    // Each listener has a delivery record, but the group heard one utterance.
    if (action === 'say' && e.audience && e.audience[0] !== e.proposal.target)
      continue
    const last = list[list.length - 1]
    if (
      last &&
      last.tick === e.tick &&
      action !== 'say' &&
      !wildActions.includes(action) &&
      last.events[0].proposal?.action === action
    ) {
      last.events.push(e)
    } else
      list.push({
        tick: e.tick,
        events: [e],
        key: [
          e.tick,
          e.actor,
          action,
          ...(action === 'say' ? [e.proposal.target] : []),
        ].join('-'),
      })
  }
  // Keep a boat visible as it reaches shore, even if no other decisions
  // were recorded between its departure and arrival.
  return list.flatMap((frame, i) => {
    if (frame.events[0].proposal?.action !== 'arrival') return [frame]
    const approach = {
      tick: frame.tick,
      events: [],
      key: frame.key + '-approach',
    }
    const previous = list[i - 1]
    if (
      previous &&
      previous.tick < frame.tick &&
      frame.events.some((e) => e.proposal?.target === e.location)
    ) {
      const rules = snapshot.state.atlas?.rules
      const length =
        (rules?.distance ?? 8) * (rules?.climate === 'rough' ? 2 : 1)
      const midway = frame.tick - length / 2
      if (midway > previous.tick)
        return [
          { tick: midway, events: [], key: frame.key + '-return' },
          approach,
          frame,
        ]
    }
    return [approach, frame]
  })
}

export function scene(
  snapshot: Snapshot,
  list: Frame[],
  index: number,
  hour: number,
) {
  const { agents, atlas } = snapshot.state
  const a = atlas!
  const locations: Record<string, string> = Object.fromEntries(
    Object.entries(agents).map(([id, p]) => [id, p.location]),
  )
  const trips: Record<string, Passage> = { ...a.passages }
  const homes = { ...a.settlements }
  // Reconstruct earlier positions from the checkpoint. Use actual landfalls,
  // since a navigation failure can return the boat to its original island.
  for (let i = list.length - 1; i > index; i--) {
    for (const e of list[i].events) {
      const id = e.actor
      switch (e.proposal?.action) {
        case 'parent':
          if (e.birth) delete locations[e.birth]
          break
        case 'travel':
          delete trips[id]
          locations[id] = e.location
          break
        case 'arrival':
          if (e.proposal.target)
            trips[id] = {
              origin: e.proposal.target,
              destination: e.location,
              arrival: e.tick,
            }
          locations[id] = 'sea_' + id
          break
        case 'death':
        case 'move':
          locations[id] = e.location
          break
        case 'settle':
          delete homes[id]
      }
    }
  }
  for (const [id, b] of Object.entries(a.births ?? {}))
    if (b.hour > hour) delete locations[id]
  return { locations, trips, homes }
}

export function boatPoint(from: Point, to: Point, fraction: number) {
  const t = Math.min(1, Math.max(0, fraction))
  const dx = to.x - from.x,
    dy = to.y - from.y
  if (!dx && !dy)
    return {
      x: from.x + 145 * Math.sin(Math.PI * t),
      y: from.y + 119 + 13 * Math.sin(Math.PI * t * 2),
    }
  // Draw only the water leg between the elliptical shores.
  const edge = 1 / Math.hypot(dx / 182, dy / 125)
  const f = edge + (1 - 2 * edge) * t
  return { x: from.x + dx * f, y: from.y + dy * f }
}
