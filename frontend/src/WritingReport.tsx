import { useState } from 'react'
import { islandOf } from './islandHistory'

const milestones = [
  [
    'writing',
    'First written message',
    'A resident left a mark on wood or stone.',
  ],
  [
    'public',
    'Public information system',
    'Two authors contributed to a fixed object and a third person read it.',
  ],
  [
    'history',
    'Historical record',
    'A writer cited a past action from their own memory. The account may be inaccurate.',
  ],
  [
    'agreement',
    'Written agreement',
    'Two people explicitly signed the same entry. Signatures have no automatic legal effect.',
  ],
  [
    'education',
    'Educational institution (possible)',
    'Two different learners studied explanations on the same fixed object at least 24 hours apart. This suggests recurring teaching.',
  ],
] as const

type Entry = {
  root: string
  title?: string
  text: string
  author: string
  material: string
  site: string
  hour: number
  fixed?: boolean
  key?: string
  explained?: number
  signers: Record<string, number>
  readers: Record<string, number>
  pupils?: Record<string, number>
  reference?: { hour: number; action: string }
}
type First = { hour: number; actor: string; mark: string; site: string }
export type Writing = {
  items: Record<string, Entry>
  sites: Record<string, string[]>
  carried: Record<string, string>
  first: Record<string, Partial<Record<(typeof milestones)[number][0], First>>>
}

export default function WritingReport({
  data,
  homes,
  scope,
  person,
  place,
  seek,
}: {
  data: Writing
  homes: Record<string, string>
  scope: string
  person: (id: string) => string
  place: (id: string) => string
  seek: (hour: number) => void
}) {
  const [limit, more] = useState(20)
  const [selected, focus] = useState('')
  const groups = scope ? [scope] : Object.keys(homes).sort()
  const locations = new Map<string, string>()
  for (const [loc, ids] of Object.entries(data.sites))
    for (const id of ids) locations.set(id, place(loc))
  for (const [actor, id] of Object.entries(data.carried))
    locations.set(id, 'Carried by ' + person(actor))
  const entries = Object.entries(data.items)
    .filter(([, e]) =>
      selected
        ? e.root === selected
        : !scope || islandOf(homes, e.site) === scope,
    )
    .sort(([a, x], [b, y]) => y.hour - x.hour || a.localeCompare(b))
  const names = (record: Record<string, number>) =>
    Object.entries(record)
      .map(([id, h]) => person(id) + ' · h' + h)
      .join(', ') || 'None'
  return (
    <>
      <h3>Writing milestones</h3>
      <small>
        First observed use on each island. Expand each milestone to see the
        evidence required. Select an hour to visit its checkpoint or open the
        object to inspect the evidence.
      </small>
      <div className="ir-scroll">
        <table>
          <thead>
            <tr>
              <th>Milestone</th>
              {groups.map((g) => (
                <th key={g}>Island {g}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {milestones.map(([key, label, rule]) => (
              <tr key={key}>
                <th scope="row">
                  <details>
                    <summary>{label}</summary>
                    <small>{rule}</small>
                  </details>
                </th>
                {groups.map((g) => {
                  const f = data.first[g]?.[key]
                  return (
                    <td key={g}>
                      {f ? (
                        <>
                          <button onClick={() => seek(f.hour)}>
                            Hour {f.hour}
                          </button>
                          <div>{person(f.actor)}</div>
                          <button
                            onClick={() => focus(data.items[f.mark].root)}
                          >
                            Open {f.mark}
                          </button>
                        </>
                      ) : (
                        '—'
                      )}
                    </td>
                  )
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <h3>
        {selected ? 'Object ' + selected : 'Inscriptions'} · {entries.length}
      </h3>
      {selected ? (
        <button onClick={() => focus('')}>All inscriptions</button>
      ) : (
        <small>
          Entries appear under the island where they were written. Its current
          location is shown separately.
        </small>
      )}
      {!entries.length && <p>No inscriptions recorded here yet.</p>}
      {entries.slice(0, limit).map(([id, e]) => {
        const root = data.items[e.root]
        return (
          <article key={id} className="ir-mark">
            <div className="row">
              <strong>
                {root.title} · {e.material} · {id}
              </strong>
              <button onClick={() => seek(e.hour)}>View hour {e.hour}</button>
            </div>
            <small>
              By {person(e.author)} · {place(e.site)} · Now {locations.get(id)}
            </small>
            <p dir="auto">{e.text}</p>
            {e.reference && (
              <div>
                References {e.reference.action} at hour {e.reference.hour}
              </div>
            )}
            {e.key && (
              <div>
                Author’s explanation at hour {e.explained} · {e.key}
              </div>
            )}
            <details>
              <summary>
                Readers {Object.keys(e.readers).length} · Signatures{' '}
                {Object.keys(e.signers).length}
              </summary>
              <div>First reads · {names(e.readers)}</div>
              <div>Signed by · {names(e.signers)}</div>
              {root.pupils && (
                <div>First study at this object · {names(root.pupils)}</div>
              )}
            </details>
            {root.fixed && !selected && (
              <button onClick={() => focus(e.root)}>
                Show object {e.root}
              </button>
            )}
          </article>
        )
      })}
      {entries.length > limit && (
        <button onClick={() => more(limit + 20)}>Show more inscriptions</button>
      )}
    </>
  )
}
