import type { Snapshot } from './Inspector'

export type Event = Snapshot['events'][number]
export type History = { through: number; events: Event[] }

// Inspection pages end at a committed hour. The first hour in a full page
// can be cut in half, so retrieve that entire hour again on the next page.
export async function history(
  snapshot: Snapshot,
  cache: History,
  read: (tick: number) => Promise<Event[]>,
): Promise<History> {
  const through = snapshot.state.tick
  if (cache.through >= through)
    return { through, events: cache.events.filter((e) => e.tick <= through) }
  let page = snapshot.events
  let end = through
  const chunks: Event[][] = []
  while (end > cache.through) {
    const start = page.length === 500 ? page[0].tick : cache.through
    if (start > end) throw Error('Invalid checkpoint range')
    if (start === end) {
      // We cannot tell whether this hour contains more than 500 records.
      throw Error(
        'One hour reached the inspection limit. Use the full JSON export for this run.',
      )
    }
    chunks.push(
      page.filter(
        (e) => e.tick > Math.max(start, cache.through) && e.tick <= end,
      ),
    )
    if (start <= cache.through) break
    end = start
    page = await read(end)
  }
  return { through, events: cache.events.concat(chunks.reverse().flat()) }
}

export function islandOf(homes: Record<string, string>, site: string) {
  if (!site || site.startsWith('sea_') || site === 'deceased') return undefined
  return Object.keys(homes).find(
    (g) => homes[g] === 'beach_' + site.split('_').at(-1),
  )
}

export const accepted = (e: Event) => e.outcome === 'accepted'
export const action = (e: Event) => e.proposal?.action ?? e.source ?? 'unknown'
export const delivered = (e: Event) =>
  accepted(e) && action(e) === 'say' && !!e.proposal?.target
export const trade = (e: Event) =>
  ['accept', 'buy', 'buy_method', 'fulfill', 'work', 'treaty_trade'].includes(
    action(e),
  )
export const cross = (e: Event, origin: Record<string, string>) => {
  const target = e.proposal?.target
  return (
    !!target &&
    !!origin[target] &&
    !!origin[e.actor] &&
    origin[e.actor] !== origin[target]
  )
}
export function activity(events: Event[], origins: Record<string, string>) {
  const valid = events.filter(accepted)
  const messages = valid.filter(delivered)
  const senders = new Set(messages.map((e) => e.actor))
  const pairs = new Map<string, Set<string>>()
  for (const e of messages) {
    const pair = [e.actor, e.proposal!.target!].sort().join('/')
    if (!pairs.has(pair)) pairs.set(pair, new Set())
    pairs.get(pair)!.add(e.actor)
  }
  const count = (verb: string) => valid.filter((e) => action(e) === verb).length
  const gathered = (item: string) =>
    valid
      .filter((e) => action(e) === 'gather' && e.proposal?.resource === item)
      .reduce((n, e) => n + (e.harvest ?? 1), 0)
  return {
    messages: messages.length,
    speakers: senders.size,
    pairs: pairs.size,
    reciprocal: [...pairs.values()].filter((s) => s.size === 2).length,
    foreign: messages.filter((e) => cross(e, origins)).length,
    last: messages.at(-1)?.tick,
    moves: count('move'),
    gathered: count('gather'),
    food: gathered('food'),
    water: gathered('water'),
    wood: gathered('wood'),
    departures: count('travel'),
    landings: count('arrival'),
    arrivals: valid.filter(
      (e) => action(e) === 'arrival' && e.location !== e.proposal?.target,
    ).length,
    trades: valid.filter(trade).length,
    gifts: count('give'),
    designs: count('design'),
    validated: valid.filter((e) => e.stage === 'validated').length,
    settlements: count('settle'),
    conflicts: count('dispute') + count('contest') + count('press_claim'),
    agreements: count('agree'),
    contacts: valid.reduce((n, e) => n + (e.first_contact?.length ?? 0), 0),
    births: valid.filter((e) => e.birth).length,
    deaths: count('death'),
    total: valid.length,
  }
}
export function daily(
  events: Event[],
  tick: number,
  origins: Record<string, string>,
) {
  const days = Array.from({ length: Math.ceil(tick / 24) }, (): Event[] => [])
  for (const e of events) days[Math.floor((e.tick - 1) / 24)]?.push(e)
  return days.map((rows, i) => ({
    day: i + 1,
    end: Math.min(tick, (i + 1) * 24),
    ...activity(rows, origins),
  }))
}

export function links(snapshot: Snapshot, residents: string[]) {
  const { agents, atlas } = snapshot.state
  const present = new Set(residents)
  const seen = new Set<string>()
  const result: {
    left: string
    right: string
    type: string
    terms?: string
  }[] = []
  for (const left of present) {
    const a = agents[left]
    for (const right of new Set([
      ...Object.keys(a.bonds ?? {}),
      ...Object.keys(a.pacts ?? {}),
    ])) {
      const key = [left, right].sort().join('/')
      if (
        seen.has(key) ||
        left === right ||
        !agents[right] ||
        atlas?.deaths[right] !== undefined
      )
        continue
      seen.add(key)
      const ab = a.bonds?.[right],
        ba = agents[right].bonds?.[left]
      if (ab && ba) {
        const scores = [ab.affinity, ab.trust, ba.affinity, ba.trust]
        // Same mutual thresholds as genesis.social.relationship.
        if (Math.min(...scores) >= 15)
          result.push({ left, right, type: 'friendship' })
        if (Math.max(...scores) <= -15)
          result.push({ left, right, type: 'rivalry' })
      }
      for (const [type, terms] of Object.entries(a.pacts?.[right] ?? {}))
        result.push({ left, right, type, terms })
    }
  }
  return result
}
