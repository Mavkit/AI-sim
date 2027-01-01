type Group = {
  name: string
  seat: string
  members: string[]
  guard: string[]
  envoy: string | null
  custom: { title: string; belief: string } | null
  specialty: string | null
  ballot: {
    action: string
    yes: string[]
    no: string[]
    until: number
    target?: string
    title?: string
  } | null
  offers: Record<
    string,
    {
      pact: string
      until: number
      delivered: boolean
      resource?: string
      requested?: string
    }
  >
}
type Entry = {
  hour: number
  kind: string
  site: string
  group: string
  other?: string
  title?: string
  policy?: string
  paid?: string
  received?: string
  person?: string
  winner?: string
  loser?: string
  fatal?: boolean
  item?: string
  pact?: string
  group_name?: string
  other_name?: string
}
export type Civic = {
  groups: Record<string, Group>
  relations: Record<
    string,
    {
      war?: boolean
      peace?: boolean
      trade?: Record<string, string>
      alliance?: boolean
    }
  >
  lands: Record<string, string>
  history: Entry[]
  totals: Record<string, Record<string, number>>
  heritage: Record<string, Entry[]>
}
const words = (s: string) => s.replaceAll('_', ' ')
export default function Civilizations({
  data,
  here,
  place,
  person,
  seek,
}: {
  data: Civic
  here: (site: string) => boolean
  place: (site: string) => string
  person: (key: string) => string
  seek: (hour: number) => void
}) {
  const name = (g: string) => data.groups[g]?.name ?? g
  const local = (g: string) => !!data.groups[g] && here(data.groups[g].seat)
  const groups = Object.entries(data.groups).filter(([g]) => local(g))
  const land = Object.entries(data.lands)
  const links = Object.entries(data.relations).filter(([pair]) =>
    pair.split(':').some(local),
  )
  const total = (key: string) =>
    Object.entries(data.totals).reduce(
      (n, [site, c]) => n + (here(site) ? (c[key] ?? 0) : 0),
      0,
    )
  const stories = Object.values(data.heritage).filter((tales) =>
    tales.some((e) => here(e.site)),
  ).length
  const history = data.history.filter(
    (e) => here(e.site) || local(e.group) || (e.other && local(e.other)),
  )
  return (
    <>
      <h3>Civilizations</h3>
      <small>
        Communities are voluntary councils. Each island can have several or
        none. Council and treaty counts follow the council seat. Exchanges and
        battles count where they happened.
      </small>
      <div className="ir-metrics">
        <div>
          Councils<strong>{groups.length}</strong>
        </div>
        <div>
          Active wars<strong>{links.filter(([, r]) => r.war).length}</strong>
        </div>
        <div>
          Treaty exchanges<strong>{total('exchange')}</strong>
        </div>
        <div>
          Battles<strong>{total('battle')}</strong>
        </div>
      </div>
      {!groups.length && (
        <p>
          No council has been ratified here. A second resident must join a
          proposed council before it can govern.
        </p>
      )}
      {groups.map(([id, c]) => (
        <div key={id} className="ir-callout">
          <strong>
            {c.name} · {place(c.seat)}
          </strong>
          <span>
            {c.members.length} members · {c.guard.length} guards ·{' '}
            {c.specialty ? 'Specialty in ' + c.specialty : 'No specialty'} ·{' '}
            {c.envoy ? 'Envoy ' + person(c.envoy) : 'No envoy'}
          </span>
          {c.custom && (
            <span>
              <b>{c.custom.title}</b> — {c.custom.belief}
            </span>
          )}
          <span>
            Territory ·{' '}
            {land
              .filter(([, g]) => g === id)
              .map(([loc]) => place(loc))
              .join(', ') || 'Unclaimed'}
          </span>
          {c.ballot && (
            <span>
              Voting on {words(c.ballot.action)}{' '}
              {c.ballot.title ?? (c.ballot.target ? name(c.ballot.target) : '')}{' '}
              · {c.ballot.yes.length} yes · {c.ballot.no.length} no · closes H
              {c.ballot.until}
            </span>
          )}
          {Object.entries(c.offers).map(([h, o]) => (
            <span key={h}>
              {words(o.pact)} with {name(h)}{' '}
              {o.resource && ' · ' + o.resource + ' for ' + o.requested} ·{' '}
              {o.delivered ? 'Awaiting vote' : 'Awaiting delivery'} · expires H
              {o.until}
            </span>
          ))}
        </div>
      ))}
      <h3>Relations and trade</h3>
      {!links.length && (
        <p>No active treaties or wars involving these councils.</p>
      )}
      {links.map(([pair, r]) => {
        const [a, b] = pair.split(':')
        return (
          <div key={pair} className="ir-callout">
            <b>
              {name(a)} ↔ {name(b)}
            </b>
            <span>
              {[
                r.war && 'At war',
                r.peace && 'Peace treaty',
                r.alliance && 'Defensive alliance',
                r.trade && 'Trade · ' + r.trade[a] + ' for ' + r.trade[b],
              ]
                .filter(Boolean)
                .join(' · ')}
            </span>
          </div>
        )
      })}
      <h3>Shared history</h3>
      <small>
        {stories} residents learned stories from parents about events here.
        Showing relevant entries from the latest 160 events worldwide.
      </small>
      {history.length > 0 && (
        <div className="ir-scroll">
          <table>
            <thead>
              <tr>
                <th>Hour</th>
                <th>Council</th>
                <th>Event</th>
                <th>Place</th>
              </tr>
            </thead>
            <tbody>
              {history
                .slice()
                .reverse()
                .map((e, i) => (
                  <tr key={i}>
                    <td>
                      <button onClick={() => seek(e.hour)}>H{e.hour}</button>
                    </td>
                    <td>
                      {e.group_name ?? name(e.group)}
                      {e.other ? ' ↔ ' + (e.other_name ?? name(e.other)) : ''}
                    </td>
                    <td>
                      {words(e.kind)}{' '}
                      {e.title ?? e.item ?? words(e.policy ?? e.pact ?? '')}
                      {e.person && person(e.person)}
                      {e.paid && ' · ' + e.paid + ' for ' + e.received}
                      {e.loser &&
                        ' · ' +
                          person(e.loser) +
                          (e.fatal ? ' died' : ' injured')}
                    </td>
                    <td>{place(e.site)}</td>
                  </tr>
                ))}
            </tbody>
          </table>
        </div>
      )}
    </>
  )
}
