import type { Snapshot } from './Inspector'
import { islandOf } from './islandHistory'

type Stock = Record<string, number>
export type Generations = {
  relationships?: Record<
    string,
    {
      preferences: {
        companionship: number
        children: number
        independence: number
        legacy: number
        caregiving: number
      }
      outlook?: {
        hour: number
        site: string
        people_here: number
        most_seen_here: number
        children_here: number
        known_deaths: number
        family: number
        concern: number
        legacy: number
        attraction: Stock
      }
      ties: Stock
      care_given: number
      care_joy: number
      last_care?: { hour: number; child: string }
    }
  >
  year_hours: number
  depth: Record<string, number>
  children: Record<string, string[]>
  care: Record<string, Stock>
  estates: Record<
    string,
    {
      site: string
      hour: number
      shares: Record<string, Stock>
      collected: Record<string, number>
    }
  >
  conflicts: {
    site: string
    hour: number
    winner: string
    loser: string
    injury: number
    fatal: boolean
  }[]
}

export default function GenerationsReport({
  snapshot,
  scope,
  choose,
  seek,
  person,
}: {
  snapshot: Snapshot
  scope: string
  choose: (id: string) => void
  seek: (hour: number) => void
  person: (id: string) => string
}) {
  const { agents, atlas, tick } = snapshot.state
  const a = atlas!
  const g = a.generations!
  const here = (loc: string) => !scope || islandOf(a.homes, loc) === scope
  const alive = (k: string) => a.deaths[k] === undefined
  const residents = Object.keys(agents).filter(
    (k) => alive(k) && here(agents[k].location),
  )
  const births = Object.entries(a.births ?? {}).filter(([, b]) =>
    here(b.site ?? ''),
  )
  const estates = Object.entries(g.estates).filter(([, e]) => here(e.site))
  const contests = g.conflicts.filter((e) => here(e.site))
  const pacts = (kind: string) =>
    residents.flatMap((k) =>
      Object.entries(agents[k].pacts ?? {})
        .filter(
          ([other, terms]) =>
            terms[kind] !== undefined &&
            (k < other || !residents.includes(other)),
        )
        .map(([other]) => [k, other]),
    )
  const families = pacts('family')
  const romances = pacts('romance')
  const adults = residents.filter(
    (k) => agents[k].age >= 18 && g.relationships?.[k],
  )
  const invitations = adults.flatMap((to) =>
    Object.entries(agents[to].invitations ?? {})
      .filter(
        ([from, invite]) =>
          invite.pact === 'family' && alive(from) && tick - invite.tick < 48,
      )
      .map(([from, invite]) => ({ from, to, invite })),
  )
  const member = (k: string) => (
    <button key={k} onClick={() => choose(k)}>
      {person(k)}
      {alive(k) ? ' · age ' + agents[k].age : ' · died H' + a.deaths[k]}
    </button>
  )
  const jump = (n: number) => <button onClick={() => seek(n)}>Hour {n}</button>
  return (
    <>
      <h3>Generations</h3>
      <small>
        {Math.floor(tick / g.year_hours)} biological years elapsed ·{' '}
        {g.year_hours} hours per year. Population and active family pacts follow
        current residents. Births, estates and contests count at the site where
        they occurred.
      </small>
      <div className="ir-metrics">
        <div>
          Births<strong>{births.length}</strong>
        </div>
        <div>
          Under 18
          <strong>{residents.filter((k) => agents[k].age < 18).length}</strong>
        </div>
        <div>
          Adult descendants
          <strong>
            {
              residents.filter((k) => g.depth[k] > 1 && agents[k].age >= 18)
                .length
            }
          </strong>
        </div>
        <div>
          Fatal contests
          <strong>{contests.filter((e) => e.fatal).length}</strong>
        </div>
      </div>
      {a.continuity && (
        <>
          <h3>Romantic partnerships · {romances.length}</h3>
          {romances.map(([x, y]) => (
            <div className="ir-line" key={x + y}>
              {member(x)} ↔ {member(y)}
            </div>
          ))}
          <details>
            <summary>Local losses and hopes for the future</summary>
            <small>
              Each adult’s last observation, before acting. People may have
              moved away. Interest and concern are scores out of 100. A family
              pact and a separate choice to become a parent are required for a
              birth.
            </small>
            {adults.map((k) => {
              const o = g.relationships![k].outlook
              if (!o) return null
              return (
                <div className="ir-line" key={k}>
                  {member(k)} {jump(o.hour)}
                  <div>
                    {o.site} · {o.people_here} people present, including{' '}
                    {o.children_here} children · local peak {o.most_seen_here} ·{' '}
                    {o.known_deaths} known deaths
                  </div>
                  <div>
                    Concern about extinction {o.concern} · Interest in children{' '}
                    {o.family} · Legacy {o.legacy}
                  </div>
                  {Object.entries(o.attraction).map(([other, score]) => (
                    <div key={other}>
                      Attraction toward {member(other)} · {score}/100
                    </div>
                  ))}
                </div>
              )
            })}
          </details>
        </>
      )}
      <h3>Living generations</h3>
      {residents.length === 0 && <small>No living residents here.</small>}
      {Array.from(new Set(residents.map((k) => g.depth[k])))
        .sort((a, b) => a - b)
        .map((depth) => {
          const people = residents.filter((k) => g.depth[k] === depth)
          return (
            <details key={depth}>
              <summary>
                {depth === 1 ? 'Founders' : 'Generation ' + depth} ·{' '}
                {people.length}
              </summary>
              {people.map((k) => (
                <div className="ir-line" key={k}>
                  {member(k)}
                  {g.children[k].length > 0 && (
                    <> Children {g.children[k].map(member)}</>
                  )}
                </div>
              ))}
            </details>
          )
        })}
      {g.relationships && (
        <>
          <h3>Open family invitations · {invitations.length}</h3>
          {invitations.map(({ from, to, invite }) => (
            <div className="ir-line" key={from + to}>
              {jump(invite.tick)} {member(from)} → {member(to)} · {invite.terms}
              {agents[from].location !== agents[to].location && ' · apart'}
            </div>
          ))}
          <details>
            <summary>
              Relationships and caregiving · {adults.length} adults
            </summary>
            <small>
              Personal preferences and attachment range from 0 to 100. The
              strongest living tie shown can be a relative or friend. A
              preference is not a commitment. Care counts needed supplies given
              to dependent children.
            </small>
            {adults.map((k) => {
              const profile = g.relationships![k]
              const pref = profile.preferences
              const closest = Object.entries(profile.ties)
                .filter(([other, score]) => alive(other) && score > 0)
                .sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]))[0]
              return (
                <div className="ir-line" key={k}>
                  {member(k)}
                  <div>
                    Companionship {pref.companionship} · Independence{' '}
                    {pref.independence} · Desire for children {pref.children} ·
                    Caregiving {pref.caregiving} · Legacy {pref.legacy}
                  </div>
                  {closest && (
                    <div>
                      Strongest attachment · {member(closest[0])} · {closest[1]}
                      /100
                    </div>
                  )}
                  {profile.last_care && (
                    <div>
                      Care given · {profile.care_given} units · Last helped{' '}
                      {member(profile.last_care.child)} at{' '}
                      {jump(profile.last_care.hour)} · Happiness bonus +
                      {profile.care_joy}
                    </div>
                  )}
                </div>
              )
            })}
          </details>
        </>
      )}
      <h3>Active family pacts · {families.length}</h3>
      {families.map(([x, y]) => (
        <div className="ir-line" key={x + y}>
          {member(x)} ↔ {member(y)}
        </div>
      ))}
      <h3>Parentage and care</h3>
      {!births.length && <small>No births recorded here.</small>}
      {births.map(([k, b]) => (
        <div className="ir-line" key={k}>
          {jump(b.hour)} {member(k)} · parents {b.parents?.map(member)} ·
          supplied by parents {g.care[k].food} food and {g.care[k].water} water
        </div>
      ))}
      <h3>Inheritance</h3>
      <small>
        Personal supplies pass to living children, then family partners or
        parents if there are no living children. Heirs collect at the site of
        death.
      </small>
      {!estates.length && <p>No estates with heirs here.</p>}
      {estates.map(([k, e]) => (
        <details key={k}>
          <summary>
            {person(k)} · {e.site} · hour {e.hour}
          </summary>
          {Object.entries(e.shares).map(([heir, items]) => (
            <div className="ir-line" key={heir}>
              {member(heir)} ·{' '}
              {Object.entries(items)
                .map(([item, n]) => n + ' ' + item)
                .join(' · ')}{' '}
              ·{' '}
              {e.collected[heir] !== undefined
                ? 'Collected at hour ' + e.collected[heir]
                : alive(heir)
                  ? 'Awaiting collection'
                  : 'Uncollected'}
            </div>
          ))}
        </details>
      ))}
      <h3>Contested claims</h3>
      {!contests.length && <small>No contests here.</small>}
      {contests.map((c, i) => (
        <div className="ir-line" key={i}>
          {jump(c.hour)} {member(c.winner)} won the claim · {member(c.loser)}{' '}
          lost {c.injury} health {c.fatal ? '· fatal' : ''}
        </div>
      ))}
    </>
  )
}
