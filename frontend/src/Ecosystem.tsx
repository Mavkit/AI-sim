import type { Snapshot } from './Inspector'
import type { Event } from './islandHistory'
type Counts = Record<string, number>
type Zone = {
  stock: Counts
  capacity: Counts
  herds: Record<string, { size: number; tended: number }>
  plots: Record<string, { ready: number; yield: number; owner: string }>
}
export type Ecology = {
  season: string
  zones: Record<string, string>
  sites: Record<string, Zone>
  regions: Record<
    string,
    {
      coast?: {
        stock: number
        capacity: number
        shore_before: number
        notes: string[]
        trips: number
        caught: number
        injuries: number
      }
      profile: string
      fertility: number
      initial: Counts
      totals: Counts
      losses: Counts
    }
  >
  history: {
    hour: number
    values: Record<string, { fish: number; wild: number; trees: number }>
  }[]
  bags: Record<string, Counts>
  offers: Record<
    string,
    { site: string; give: string; want: string; hour: number }
  >
}
const sum = (values: number[]) => values.reduce((a, b) => a + b, 0)
const describe = (items: Counts) =>
  Object.entries(items)
    .sort(([a], [b]) => a.localeCompare(b))
    .map(([key, n]) => key + ' ' + n)
    .join(' · ')
const verbs = new Set([
  'use',
  'fish',
  'hunt',
  'tame',
  'tend',
  'plant',
  'reap',
  'collect',
  'make',
  'list_trade',
  'take_trade',
  'cancel_trade',
])
export default function Ecosystem({
  snapshot,
  scope,
  events,
  seek,
  person,
  place,
}: {
  snapshot: Snapshot
  scope: string
  events: Event[]
  seek: (n: number) => void
  person: (id: string) => string
  place: (s: string) => string
}) {
  const { atlas, sites = {}, agents, tick } = snapshot.state
  const d = atlas!.ecology!
  const works = atlas!.scarcity
  const groups = scope ? [scope] : Object.keys(d.regions).sort()
  const locations = Object.keys(d.sites)
    .filter((l) => groups.includes(d.zones[l]))
    .sort()
  const stats = groups.map((g) => {
    const locs = locations.filter((l) => d.zones[l] === g)
    const region = d.regions[g]
    const total = (item: string) =>
      sum(locs.map((l) => sites[l]?.stock[item] ?? 0))
    const numbers = Object.fromEntries(
      Object.keys(region.initial)
        .sort()
        .map((name) => [
          name,
          sum(locs.map((l) => d.sites[l].stock[name] ?? 0)),
        ]),
    )
    return {
      g,
      region,
      locs,
      total,
      numbers,
      wild: sum(Object.values(numbers)),
      herds: sum(
        locs.flatMap((l) => Object.values(d.sites[l].herds).map((h) => h.size)),
      ),
    }
  })
  const decisions = events.filter((e) =>
    ['gather', 'collect', 'fish', 'hunt', 'reap', 'move'].includes(
      e.proposal?.action ?? '',
    ),
  )
  const blocked = decisions.filter((e) => e.outcome === 'resource_mismatch')
  const sand = decisions.filter(
    (e) =>
      e.outcome === 'accepted' &&
      e.proposal?.action === 'collect' &&
      e.proposal.target === 'sand',
  )
  const records = events
    .filter(
      (e) =>
        verbs.has(e.proposal?.action ?? '') &&
        ['accepted', 'escaped_boar', 'rough_seas'].includes(e.outcome ?? ''),
    )
    .slice(-15)
    .reverse()
  const offers = Object.entries(d.offers).filter(([, o]) =>
    locations.includes(o.site),
  )
  const bags = Object.entries(d.bags).filter(
    ([id, goods]) =>
      locations.includes(agents[id]?.location) && Object.keys(goods).length,
  )
  return (
    <>
      <h3>Ecosystem · {d.season}</h3>
      <div className="ir-metrics">
        <div>
          Wild animals<strong>{sum(stats.map((r) => r.wild))}</strong>
        </div>
        <div>
          Livestock<strong>{sum(stats.map((r) => r.herds))}</strong>
        </div>
        <div>
          Food spoiled
          <strong>
            {sum(stats.map((r) => r.region.totals['spoiled food'] ?? 0))}
          </strong>
        </div>
        <div>
          Boar incidents
          <strong>
            {sum(stats.map((r) => r.region.totals['boar encounters'] ?? 0))}
          </strong>
        </div>
      </div>
      <small>
        Seasons change every 30 hours. Wild counts include marine life. Forage
        is the separate food stock available to gather. Spoilage and incidents
        are cumulative.
      </small>
      <div className="ir-scroll">
        <table>
          <thead>
            <tr>
              <th>Island</th>
              <th>Conditions</th>
              <th>Weather</th>
              <th>Forage</th>
              <th>Water</th>
              <th>Wood</th>
              <th>Fish</th>
              <th>Livestock</th>
              <th>Trades</th>
            </tr>
          </thead>
          <tbody>
            {stats.map(({ g, region, total, numbers, herds }) => (
              <tr key={g}>
                <th>{g}</th>
                <td>{region.profile}</td>
                <td>
                  {atlas!.survival?.weather[atlas!.homes[g].split('_')[1]] ??
                    '—'}
                </td>
                <td>{total('food')}</td>
                <td>{total('water')}</td>
                <td>{total('wood')}</td>
                <td>{numbers.fish ?? 0}</td>
                <td>{herds}</td>
                <td>{region.totals.trades ?? 0}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {stats.some(({ region }) => region.coast) && (
        <details open>
          <summary>Coastal clues and offshore fishing</summary>
          <small>
            Current conditions at each beach. Trips, catches and injuries are
            cumulative. Offshore stocks are separate from the fish counts above.
          </small>
          {stats.map(({ g, region }) => {
            const c = region.coast
            if (!c) return null
            const shore = d.sites[atlas!.homes[g]].stock.fish
            return (
              <div key={g} className="ir-line">
                <strong>Island {g}</strong> · {shore} fish in the shallows ·{' '}
                {c.stock}/{c.capacity} offshore
                <div>
                  Trips {c.trips} · Fish caught offshore {c.caught} · Injuries{' '}
                  {c.injuries}
                </div>
                {shore < c.shore_before && (
                  <div>
                    Fish in the shallows have thinned since the last tide.
                  </div>
                )}
                {c.stock > 0 && (
                  <div>
                    {c.stock >= 4
                      ? 'A large school of fish breaks the surface beyond reach of shore.'
                      : 'A few fish surface far beyond the shallows.'}
                  </div>
                )}
                {c.notes.map((note) => (
                  <div key={note}>{note}</div>
                ))}
              </div>
            )
          })}
        </details>
      )}
      {works && (
        <details>
          <summary>
            Resource choices · {sum(sand.map((e) => e.harvest ?? 0))} sand
            collected · Blocked mismatches {blocked.length}
          </summary>
          <small>
            Through hour {tick} · {decisions.length} movement and harvest
            decisions ·{' '}
            {decisions.filter((e) => e.outcome === 'unavailable').length}{' '}
            unavailable. 006K through 006N block conflicting summaries. Sand can
            be intentional.
          </small>
          {blocked
            .slice(-8)
            .reverse()
            .map((e, i) => (
              <div className="ir-line" key={i}>
                <button onClick={() => seek(e.tick)}>Hour {e.tick}</button>{' '}
                {person(e.actor)} · {e.resource_action} · {e.choice_warning}
              </div>
            ))}
        </details>
      )}
      {works && (
        <>
          <h3>Land and community projects</h3>
          <small>
            Built works only. Harvest pressure resets daily. Damage slows
            renewal and falls when a site recovers. Expand a site for its
            supplies and production history.
          </small>
          {locations.map((loc) => {
            const land = works.sites[loc]
            const built = Object.entries(land.built)
            return (
              <details key={loc}>
                <summary>
                  Island {d.zones[loc]} · {place(loc)} · {land.damage}% damage ·{' '}
                  {built.map(([name]) => name).join(', ') || 'No works'}
                </summary>
                <div>
                  Harvest pressure {land.pressure} · Power {land.power} · Stored
                  rain {land.water} · Groundwater {land.ground}
                </div>
                {built.map(([name, entry]) => (
                  <div key={name}>
                    Hour {entry.hour} · {person(entry.builder)} built {name}
                  </div>
                ))}
                {land.trees.length > 0 && (
                  <div>Tree plots mature at hours {land.trees.join(', ')}</div>
                )}
                <div>Public stores · {describe(land.stores) || 'Empty'}</div>
                <div>Totals · {describe(land.totals) || 'No activity'}</div>
              </details>
            )
          })}
          {Object.entries(works.cargo)
            .filter(([, load]) => locations.includes(load.origin))
            .map(([id, load]) => (
              <div className="ir-line" key={id}>
                Cargo from {place(load.origin)} · {person(id)} · {load.item} ×{' '}
                {load.units}
              </div>
            ))}
        </>
      )}
      <h3>Wild populations</h3>
      <small>
        Each cell shows current / founding population. A depleted site can
        attract migrants from elsewhere on its island. A wild population lost
        across the island cannot return.
      </small>
      <div className="ir-scroll">
        <table>
          <thead>
            <tr>
              <th>Species</th>
              {groups.map((g) => (
                <th key={g}>Island {g}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {Object.keys(stats[0].numbers).map((kind) => (
              <tr key={kind}>
                <th>{kind}</th>
                {stats.map(({ g, numbers, region }) => (
                  <td key={g}>
                    {numbers[kind]} / {region.initial[kind]}{' '}
                    {region.initial[kind] > 0 && numbers[kind] === 0 ? (
                      <strong>
                        Lost{' '}
                        {region.losses[kind] !== undefined
                          ? '· h' + region.losses[kind]
                          : ''}
                      </strong>
                    ) : numbers[kind] === 1 ? (
                      '· last one'
                    ) : (
                      ''
                    )}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <h3>Daily changes</h3>
      <small>
        Wild animals · fish · forest wood. Select a saved hour to inspect that
        day.
      </small>
      <div className="ir-scroll" style={{ maxHeight: 270 }}>
        <table>
          <thead>
            <tr>
              <th>Hour</th>
              {groups.map((g) => (
                <th key={g}>Island {g}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {[...d.history].reverse().map((row) => (
              <tr key={row.hour}>
                <td>
                  <button onClick={() => seek(row.hour)}>{row.hour}</button>
                </td>
                {groups.map((g) => {
                  const v = row.values[g]
                  return (
                    <td key={g}>
                      {v.wild} · {v.fish} · {v.trees}
                    </td>
                  )
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <h3>Habitats, crops and materials</h3>
      <small>
        Expand an island to see stocks by site. Hunters risk injury from boars
        after hour 24. Other activities are safe from wildlife.
      </small>
      {stats.map(({ g, region, locs }) => (
        <details key={g} open={!!scope}>
          <summary>
            Island {g} · fertility {region.fertility}% ·{' '}
            {region.totals.migrations ?? 0} migrations
          </summary>
          <p>{describe(region.totals) || 'No recorded changes yet.'}</p>
          <div className="ir-grid">
            {locs.map((l) => {
              const s = d.sites[l]
              return (
                <article key={l}>
                  <h3>{place(l)}</h3>
                  <div>{describe({ ...sites[l]?.stock, ...s.stock })}</div>
                  {atlas!.minerals[l] !== undefined && (
                    <div>Mineral deposit {atlas!.minerals[l]}</div>
                  )}
                  {Object.entries(s.plots).map(([kind, c]) => (
                    <p key={kind}>
                      {kind} · {person(c.owner)} ·{' '}
                      {tick >= c.ready ? 'ready' : 'ready h' + c.ready} · yield{' '}
                      {c.yield}
                    </p>
                  ))}
                  {Object.entries(s.herds).map(([kind, h]) => (
                    <p key={kind}>
                      Domestic {kind} × {h.size} · last tended h{h.tended}
                    </p>
                  ))}
                </article>
              )
            })}
          </div>
        </details>
      ))}
      <h3>Barter and materials</h3>
      {!offers.length && <small>No current listings.</small>}
      {offers.map(([id, o]) => (
        <div key={id}>
          {person(id)} offers {o.give} for {o.want} · {place(o.site)}
        </div>
      ))}
      <details>
        <summary>Residents carrying materials · {bags.length}</summary>
        {bags.map(([id, b]) => (
          <div key={id}>
            {person(id)} · {describe(b)}
          </div>
        ))}
      </details>
      <h3>Recent activity</h3>
      {!records.length && <small>No ecosystem activity recorded yet.</small>}
      {records.map((e, i) => (
        <div key={i} className="ir-line">
          <button onClick={() => seek(e.tick)}>Hour {e.tick}</button>{' '}
          {person(e.actor)} · {place(e.location)} ·{' '}
          {e.proposal?.action.replaceAll('_', ' ')}{' '}
          {e.proposal?.target?.replaceAll('_', ' ')}{' '}
          {e.outcome === 'rough_seas'
            ? '· rough seas, no catch · −' + e.injury + ' health'
            : e.injury !== undefined
              ? '· boar injury −' + e.injury + ' health'
              : e.barter
                ? '· ' + e.barter.give + ' for ' + e.barter.want
                : e.harvest
                  ? '· +' + e.harvest + ' ' + e.product
                  : ''}
        </div>
      ))}
    </>
  )
}
