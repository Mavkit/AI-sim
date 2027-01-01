import type { Snapshot } from './Inspector'
import { islandOf, action, accepted, type Event } from './islandHistory'

type Values = Record<string, number>
type Sample = {
  population: number
  health: number | null
  happiness: number | null
}
export type Survival = {
  people: Record<
    string,
    {
      health: number
      happiness: number
      illness: number
      fatigue: number
      sleep?: number
      forced_sleeps?: number
      stress_hours?: number
      exposure: number
      achievement: number
      leisure: number
    }
  >
  capacity: Record<string, Values>
  renewed: Record<string, Values>
  shelters: string[]
  weather: Record<string, string>
  causes: Record<string, { hour: number; site: string; cause: string }>
  days: { tick: number; samples: Record<string, Sample> }[]
}

const sum = (nums: number[]) => nums.reduce((a, b) => a + b, 0)
const pct = (n: number, d: number) =>
  d ? Math.round((n / d) * 100) + '%' : '—'
const mean = (nums: number[]) =>
  nums.length ? Math.round(sum(nums) / nums.length) : '—'
function wealth(values: number[]) {
  const sorted = values.slice().sort((a, b) => a - b)
  const n = sorted.length
  const total = sum(sorted)
  return {
    median: n
      ? (sorted[Math.floor(n / 2)] + sorted[Math.floor((n - 1) / 2)]) / 2
      : '—',
    top: pct(sum(sorted.slice(-Math.ceil(n / 5))), total),
    empty: sorted.filter((n) => n === 0).length,
  }
}

export default function QualityOfLife({
  snapshot,
  scope,
  events,
  choose,
  seek,
  person,
}: {
  snapshot: Snapshot
  scope: string
  events: Event[]
  choose: (key: string) => void
  seek: (tick: number) => void
  person: (id: string) => string
}) {
  const { agents, sites = {}, atlas } = snapshot.state
  const a = atlas!
  const s = a.survival
  const here = (loc: string, g = scope) => !g || islandOf(a.homes, loc) === g
  const covered = new Set([
    ...(s?.shelters ?? []),
    ...Object.entries(snapshot.state.commons ?? {})
      .filter(([, h]) => h.built_at != null)
      .map(([loc]) => loc),
  ])
  const living = Object.keys(agents).filter((k) => a.deaths[k] === undefined)
  const ids = living.filter((k) => here(agents[k].location))
  const items = (k: string) => sum(Object.values(agents[k].inventory))
  const dist = wealth(ids.map(items))
  const need = (k: string, item: string) => agents[k].needs[item] ?? 0
  const severe = ids.filter(
    (k) => Math.max(need(k, 'food'), need(k, 'water')) >= 85,
  )
  const deaths = events.filter((e) => accepted(e) && action(e) === 'death')
  const countDeaths = (g: string) =>
    deaths.filter((e) => here(e.location, g)).length
  const counts = Object.entries(a.aid?.counts ?? {}).filter(([loc]) =>
    here(loc),
  )
  const total = (key: string) => sum(counts.map(([, row]) => row[key] ?? 0))
  const losses = Object.entries(a.aid?.losses ?? {}).filter(([, loss]) =>
    here(loss.site),
  )
  const metrics = [
    ['Happiness', s ? mean(ids.map((k) => s.people[k].happiness)) : '—'],
    ['Health', s ? mean(ids.map((k) => s.people[k].health)) : '—'],
    ['Hunger', mean(ids.map((k) => need(k, 'food')))],
    ['Thirst', mean(ids.map((k) => need(k, 'water')))],
  ]
  return (
    <>
      <h3>Quality of Life</h3>
      <small>
        Living residents at this checkpoint · averages out of 100. Lower hunger
        and thirst are better. Deaths count where they occurred. People at sea
        appear worldwide.
      </small>
      {!s && (
        <p>
          Health, happiness, weather and regrowth are recorded in 006C through
          006N.
        </p>
      )}
      <div className="ir-metrics">
        {metrics.map(([label, value]) => (
          <div key={label}>
            {label}
            <strong>{value}</strong>
          </div>
        ))}
      </div>
      <div className="ir-callout">
        <b>
          {ids.length} living · {severe.length} with hunger or thirst at 85+ ·{' '}
          {deaths.length} deaths
        </b>
        {s && (
          <span>
            {ids.filter((k) => s.people[k].illness >= 50).length} severely ill ·{' '}
            {ids.filter((k) => s.people[k].fatigue >= 85).length} exhausted ·{' '}
            {ids.filter((k) => s.people[k].exposure >= 85).length} highly
            exposed
          </span>
        )}
      </div>
      {s && (
        <small>
          Happiness is a simulated index of health, needs, energy, security,
          autonomy, relationships, achievement and leisure. Averages exclude
          deaths.
        </small>
      )}
      {s &&
        Object.values(s.people).some((v) => v.stress_hours !== undefined) && (
          <>
            <h3>Sleep and recovery</h3>
            <div className="ir-metrics">
              <div>
                Asleep now
                <strong>{ids.filter((k) => s.people[k].sleep).length}</strong>
              </div>
              <div>
                Mean fatigue
                <strong>{mean(ids.map((k) => s.people[k].fatigue))}</strong>
              </div>
              <div>
                Mean illness
                <strong>{mean(ids.map((k) => s.people[k].illness))}</strong>
              </div>
              <div>
                Forced sleeps to date
                <strong>
                  {sum(ids.map((k) => s.people[k].forced_sleeps ?? 0))}
                </strong>
              </div>
            </div>
            <small>
              Adults normally sleep eight hours after hour 17 each day. They can
              stay up four hours at a time. Fatigue forces sleep at 100. Illness
              costs health at 50.
            </small>
          </>
        )}
      {a.aid && (
        <>
          <h3>Mutual aid</h3>
          <small>
            Totals by location through this hour. Gifts count food and water
            handed over directly or delivered. Requests and promises count
            explicit messages. Leaving after a request does not establish
            intent.
          </small>
          <div className="ir-metrics">
            {[
              ['Food given', total('food')],
              ['Water given', total('water')],
              ['Gifts returned', total('returned')],
              ['Requests', total('ask')],
              ['Promises kept', total('kept')],
              ['Promises missed', total('missed')],
              ['Left after request', total('left')],
              ['Stored / taken', total('store') + ' / ' + total('take')],
            ].map(([label, n]) => (
              <div key={label}>
                {label}
                <strong>{n}</strong>
              </div>
            ))}
          </div>
          {a.aid.open
            .filter((d) => here(d.site))
            .map((d) => (
              <div key={[d.donor, d.recipient, d.item].join('-')}>
                {d.kind === 'ask'
                  ? person(d.recipient) +
                    ' asked ' +
                    person(d.donor) +
                    ' for ' +
                    d.item
                  : person(d.donor) +
                    ' promised ' +
                    d.item +
                    ' to ' +
                    person(d.recipient)}{' '}
                · by hour {d.due}
              </div>
            ))}
          {losses.length > 0 && <h4>Skills and knowledge at death</h4>}
          {losses.map(([id, loss]) => (
            <div key={id}>
              <button onClick={() => choose(id)}>{person(id)}</button> ·{' '}
              {loss.skill}
              {loss.last_methods.length > 0 &&
                ' · Last living holder of ' + loss.last_methods.join(', ')}
            </div>
          ))}
        </>
      )}
      <h3>{scope ? 'Local conditions' : 'Conditions by island'}</h3>
      <div className="ir-scroll">
        <table>
          <thead>
            <tr>
              {[
                'Island',
                'Present',
                'Happiness',
                'Health',
                'Hunger',
                'Thirst',
                'Deaths',
                'Weather',
                'Sheltered sites',
              ].map((v) => (
                <th key={v}>{v}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {(scope ? [scope] : Object.keys(a.homes).sort()).map((g) => {
              const group = living.filter((k) => here(agents[k].location, g))
              return (
                <tr key={g}>
                  <th>Island {g}</th>
                  <td>{group.length}</td>
                  <td>
                    {s ? mean(group.map((k) => s.people[k].happiness)) : '—'}
                  </td>
                  <td>
                    {s ? mean(group.map((k) => s.people[k].health)) : '—'}
                  </td>
                  <td>{mean(group.map((k) => need(k, 'food')))}</td>
                  <td>{mean(group.map((k) => need(k, 'water')))}</td>
                  <td>{countDeaths(g)}</td>
                  <td>{s?.weather[a.homes[g].slice(6)] ?? '—'}</td>
                  <td>
                    {s
                      ? Array.from(covered).filter((loc) => here(loc, g)).length
                      : '—'}
                  </td>
                </tr>
              )
            })}
          </tbody>
        </table>
      </div>
      <h3>Wealth distribution</h3>
      <small>
        Each unit of food, water or wood in personal inventory counts equally.
        Shared stores are excluded. The top fifth rounds up to whole people.
      </small>
      <div className="ir-line">
        Median {dist.median} units · top fifth holds {dist.top} · {dist.empty}{' '}
        people hold nothing
      </div>
      <h3>Resource sustainability</h3>
      <small>
        Natural reserves at this checkpoint. Regrowth and net change cover the
        time since founding.
      </small>
      <div className="ir-scroll">
        <table>
          <thead>
            <tr>
              <th>Resource</th>
              <th>Remaining</th>
              <th>Capacity</th>
              <th>Regrown</th>
              <th>Net change</th>
              <th>Held by people</th>
            </tr>
          </thead>
          <tbody>
            {['food', 'water', 'wood'].map((item) => {
              const locs = Object.keys(sites).filter(
                (loc) => here(loc) && islandOf(a.homes, loc),
              )
              const remaining = sum(
                locs.map((loc) => sites[loc].stock[item] ?? 0),
              )
              const cap = sum(locs.map((loc) => s?.capacity[loc]?.[item] ?? 0))
              const grown = sum(locs.map((loc) => s?.renewed[loc]?.[item] ?? 0))
              return (
                <tr key={item}>
                  <th>{item}</th>
                  <td>{remaining}</td>
                  <td>
                    {s
                      ? cap
                        ? cap + ' · ' + pct(remaining, cap) + ' left'
                        : '0'
                      : '—'}
                  </td>
                  <td>{s ? grown : '—'}</td>
                  <td>{s ? remaining - cap : '—'}</td>
                  <td>{sum(ids.map((k) => agents[k].inventory[item] ?? 0))}</td>
                </tr>
              )
            })}
          </tbody>
        </table>
      </div>
      {s && (
        <>
          <h3>Daily well-being</h3>
          <small>
            Up to 31 saved samples. Choose a day to inspect the checkpoint.
          </small>
          <div className="ir-scroll">
            <table>
              <thead>
                <tr>
                  <th>Checkpoint</th>
                  <th>Living</th>
                  <th>Health</th>
                  <th>Happiness</th>
                </tr>
              </thead>
              <tbody>
                {s.days.map(({ tick, samples }) => {
                  const row = samples[scope]
                  return (
                    <tr key={tick}>
                      <th>
                        <button onClick={() => seek(tick)}>
                          {tick ? 'Day ' + tick / 24 : 'Founding'}
                        </button>
                      </th>
                      <td>{row.population}</td>
                      <td>{row.health ?? '—'}</td>
                      <td>{row.happiness ?? '—'}</td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
        </>
      )}
      {deaths.length > 0 && (
        <details>
          <summary>Mortality · {deaths.length} deaths</summary>
          {deaths.map((e) => (
            <div key={e.actor} className="ir-line">
              <button onClick={() => seek(e.tick)}>Hour {e.tick}</button>{' '}
              {person(e.actor)} ·{' '}
              {s?.causes[e.actor]?.cause ?? e.proposal?.summary}
            </div>
          ))}
        </details>
      )}
      <details>
        <summary>Individual well-being · {ids.length} residents</summary>
        <div className="ir-scroll">
          <table>
            <thead>
              <tr>
                {[
                  'Resident',
                  'Health',
                  'Happiness',
                  'Hunger',
                  'Thirst',
                  'Fatigue',
                  'Illness',
                  'Exposure',
                  'Items',
                ].map((v) => (
                  <th key={v}>{v}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {ids.map((k) => {
                const v = s?.people[k]
                return (
                  <tr key={k}>
                    <th>
                      <button onClick={() => choose(k)}>{person(k)}</button>
                    </th>
                    {[
                      v?.health,
                      v?.happiness,
                      need(k, 'food'),
                      need(k, 'water'),
                      v?.fatigue,
                      v?.illness,
                      v?.exposure,
                      items(k),
                    ].map((value, i) => (
                      <td key={i}>{value ?? '—'}</td>
                    ))}
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>
      </details>
    </>
  )
}
