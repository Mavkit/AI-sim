import { Landmark, ScrollText } from 'lucide-react'
import './institutions.css'

type Motion = {
  rule: string
  resource: string | null
  target: string | null
  electorate: string[]
  support: string[]
  oppose: string[]
  proposed_at: number
}
type Organization = {
  title: string
  kind: string
  rule: string
  location: string
  proposed_at: number
  ratified_at: number | null
  members: string[]
  leader: string | null
  levy: string | null
  treasury: Record<string, number>
  grant: { resource: string; target: string } | null
  motion: Motion | null
}
type Contract = {
  kind: 'sale' | 'job' | 'loan'
  location: string
  resource: string
  requested: string
  posted_at: number
  expires: number
  borrower: string | null
}
export type InstitutionsState = {
  organizations?: Record<string, Organization>
  contracts?: Record<string, Contract>
  orders?: Record<
    string,
    {
      action: string
      author: string
      resource: string
      requested: string
      posted_at: number
    }
  >
}
export type Change = {
  organization_before?: Organization | null
  organization_after?: Organization | null
  contract_before?: Contract | null
  contract_after?: Contract | null
  levy?: { organization: string; resource: string; units: number }
}
type Entry = Change & {
  tick: number
  location: string
  actor: string
  source?: string
  outcome: string
  proposal: {
    action: string
    target?: string | null
    resource?: string | null
    organization?: string | null
  } | null
}
type Props = {
  state: InstitutionsState & {
    agents: Record<string, { location: string; name: string }>
    tick: number
  }
  events: Entry[]
  id: string
}

function deadline(now: number, start: number) {
  return (
    (now >= start + 48 ? 'Expired at hour ' : 'Open until hour ') + (start + 48)
  )
}

export default function Institutions({ state, events, id }: Props) {
  const { agents, tick } = state
  const location = agents[id].location
  const name = (key: string) => agents[key]?.name ?? key
  const names = (keys: string[]) => keys.map(name).join(', ') || 'None'
  const organizations = Object.entries(state.organizations ?? {}).filter(
    ([founder, o]) =>
      o.location === location || founder === id || o.members.includes(id),
  )
  const contracts = Object.entries(state.contracts ?? {}).filter(
    ([issuer, c]) =>
      c.location === location || issuer === id || c.borrower === id,
  )
  const history = events
    .filter((e) => {
      if (
        e.outcome !== 'accepted' &&
        e.source !== 'governance' &&
        e.source !== 'enterprise' &&
        e.source !== 'market'
      )
        return false
      const organization = e.organization_after ?? e.organization_before
      const contract = e.contract_after ?? e.contract_before
      if (!organization && !contract && !e.levy) return false
      return (
        e.location === location ||
        e.actor === id ||
        e.proposal?.target === id ||
        e.proposal?.organization === id ||
        e.levy?.organization === id ||
        contract?.borrower === id ||
        organization?.members.includes(id)
      )
    })
    .reverse()
  return (
    <div className="civic">
      <small>
        At {location} and involving {agents[id].name} elsewhere
      </small>
      <h2>
        <Landmark />
        Organizations
      </h2>
      {!organizations.length && <small>No organizations recorded here.</small>}
      {organizations.map(([founder, o]) => (
        <section className="card" aria-label={o.title} key={founder}>
          <div className="row">
            <strong>{o.title}</strong>
            <span className={o.ratified_at === null ? 'amber' : 'green'}>
              {o.ratified_at === null
                ? deadline(tick, o.proposed_at)
                : 'Ratified at hour ' + o.ratified_at}
            </span>
          </div>
          <small>
            {o.kind} · {o.location} · {o.rule} · Proposed by {name(founder)} at
            hour {o.proposed_at}
          </small>
          {o.ratified_at !== null && (
            <dl>
              <div>
                <dt>Members</dt>
                <dd>{names(o.members)}</dd>
              </div>
              <div>
                <dt>Leader</dt>
                <dd>{o.leader ? name(o.leader) : 'None'}</dd>
              </div>
              <div>
                <dt>Treasury</dt>
                <dd>
                  {Object.entries(o.treasury)
                    .map(([resource, units]) => resource + ' ' + units)
                    .join(' · ')}
                </dd>
              </div>
              {state.orders?.[founder] && (
                <div>
                  <dt>Enterprise order</dt>
                  <dd>
                    {state.orders[founder].action === 'hire'
                      ? 'Wage'
                      : 'For sale'}{' '}
                    · 1 {state.orders[founder].resource} for 1{' '}
                    {state.orders[founder].requested} · posted by{' '}
                    {name(state.orders[founder].author)} · expires at hour{' '}
                    {state.orders[founder].posted_at + 24}
                  </dd>
                </div>
              )}
              <div>
                <dt>Levy</dt>
                <dd>{o.levy ?? 'None'}</dd>
              </div>
              <div>
                <dt>Authorized grant</dt>
                <dd>
                  {o.grant
                    ? '1 ' + o.grant.resource + ' to ' + name(o.grant.target)
                    : 'None'}
                </dd>
              </div>
            </dl>
          )}
          {o.motion && (
            <div className="civic-vote">
              <b>
                Motion ·{' '}
                {[
                  o.motion.rule,
                  o.motion.resource,
                  o.motion.target && name(o.motion.target),
                ]
                  .filter(Boolean)
                  .join(' ')}
              </b>
              <small>
                {deadline(tick, o.motion.proposed_at)} ·{' '}
                {o.motion.electorate.length} eligible
              </small>
              <div>Support · {names(o.motion.support)}</div>
              <div>Oppose · {names(o.motion.oppose)}</div>
              <div>
                Uncast ·{' '}
                {names(
                  o.motion.electorate.filter(
                    (k) =>
                      !o.motion?.support.includes(k) &&
                      !o.motion?.oppose.includes(k),
                  ),
                )}
              </div>
            </div>
          )}
        </section>
      ))}
      <h2>
        <ScrollText />
        Contracts
      </h2>
      {!contracts.length && <small>No contracts recorded here.</small>}
      {contracts.map(([issuer, c]) => (
        <section
          className="card"
          key={issuer}
          aria-label={c.kind + ' from ' + name(issuer)}
        >
          <div className="row">
            <strong>
              {name(issuer)} · {c.kind}
            </strong>
            <span className="amber">
              {c.borrower ? 'Due at hour ' : 'Expires at hour '}
              {c.expires}
            </span>
          </div>
          <small>
            {c.location} · Posted at hour {c.posted_at}
          </small>
          <div>
            {c.borrower
              ? name(c.borrower) + ' borrowed 1 ' + c.resource
              : c.kind === 'job'
                ? 'Pays 1 ' + c.resource + ' to harvest 1 ' + c.requested
                : c.kind === 'loan'
                  ? 'Lends 1 ' +
                    c.resource +
                    ' against 1 ' +
                    c.requested +
                    ' as collateral'
                  : 'Offers 1 ' + c.resource + ' for 1 ' + c.requested}
          </div>
          <small>In escrow · 1 {c.borrower ? c.requested : c.resource}</small>
        </section>
      ))}
      <h2>Activity</h2>
      {!history.length && (
        <small>
          No relevant changes in the latest {events.length} run events.
        </small>
      )}
      {history.map((e, i) => {
        const org = e.organization_after ?? e.organization_before
        const contract = e.contract_after ?? e.contract_before
        const action = e.proposal?.action.replaceAll('_', ' ')
        const motion =
          e.organization_before?.motion ?? e.organization_after?.motion
        const closedVote =
          motion &&
          !e.organization_after?.motion &&
          (action === 'support' || action === 'oppose')
        const target = e.proposal?.target
        const approvalCount =
          (motion?.support.length ?? 0) + Number(action === 'support')
        const required =
          motion && e.organization_before?.rule === 'unanimity'
            ? motion.electorate.length
            : Math.floor((motion?.electorate.length ?? 0) / 2) + 1
        return (
          <div key={i} className="ins-entry">
            <small>
              Hour {e.tick} · {e.location} ·{' '}
              {e.source === 'enterprise' ||
              e.source === 'market' ||
              e.source === 'governance'
                ? 'Automatic'
                : name(e.actor)}
            </small>
            {org && (
              <div>
                {org.title} · {action}
                {motion &&
                  ['motion', 'motion expired', 'support', 'oppose'].includes(
                    action ?? '',
                  ) &&
                  ' · ' +
                    [
                      motion.rule,
                      motion.resource,
                      motion.target && name(motion.target),
                    ]
                      .filter(Boolean)
                      .join(' ')}
                {closedVote &&
                  (approvalCount >= required ? ' · passed' : ' · failed')}
                {action === 'enlist' &&
                  e.organization_before?.ratified_at === null &&
                  e.organization_after?.ratified_at != null &&
                  ' · charter ratified'}
                {e.proposal?.resource &&
                  ['contribute', 'disburse'].includes(action ?? '') &&
                  ' · 1 ' + e.proposal.resource}
                {action === 'disburse' && target && ' to ' + name(target)}
              </div>
            )}
            {contract && (
              <div>
                {contract.kind} · {action} · {name(e.actor)}
                {e.proposal?.target && ' → ' + name(e.proposal.target)}
              </div>
            )}
            {e.levy && (
              <div>
                Levy · {e.levy.units} {e.levy.resource} to{' '}
                {'charter ' + e.levy.organization}
              </div>
            )}
          </div>
        )
      })}
    </div>
  )
}
