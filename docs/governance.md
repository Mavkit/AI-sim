# Local institutions

Enable `institutions` in a trial to offer this protocol. No organization, office, treasury balance or levy exists at startup. These fixed rules describe one experimental mechanism for voluntary groups. The labels club, council and enterprise imply no extra privileges.

## Charter and membership

An adult can `found` one local organization with a title, kind and voting rule of `majority` or `unanimity`. Its identifier is the founding agent's ID. Within 48 hours a different adult must `enlist` at that site while the founder is present. Only then do both become members. A founder can cancel a pending charter with `resign`.

Other local adults can join for free. Membership in multiple organizations is allowed. Access requires physical presence at the founding site. Agents see up to three rotating local charters, public terms and balances, their voting eligibility and up to eight nearby members per charter. They also see which local levies apply to their own gathering. Other agents' personal holdings remain private.

## Motions and votes

Any member can submit one `motion` when no vote is pending. The current membership becomes the fixed electorate. Each eligible voter must explicitly choose `support` or `oppose` at the site. Proposing casts no automatic ballot. A strict majority of the entire electorate, or all members under unanimity, must support the motion. An amendment to the voting rule requires the previous rule's threshold. If passage becomes impossible the vote closes immediately. Otherwise it expires at hour 48. New members wait for the next vote. Departure by an eligible voter cancels a pending motion.

The decision event records charter state before and after voting. A successful ballot action records a valid vote, even when that vote defeats the motion. Expirations create separate governance events at the start of the hour.

## Enforcement and accounting

- A `levy` motion specifies a resource. After adoption the organization receives the next and subsequent matching units gathered by its members at this site until a `repeal` vote passes or a replacement levy is adopted. Each gather transfers at most one unit, with the lowest founder ID taking priority when several levies match. Personal gifts and previously held inventory remain exempt.
- Members can `contribute` one owned resource per action. A `grant` motion reserves one available unit for a named local member. Any member can execute a matching approved `disburse` exactly once while the beneficiary is present. A rejected or expired motion frees the reserve.
- `elect` delegates spending of unreserved funds to one member. A leader may pay any local member, including themselves, one unit per disbursement. `recall` removes this authority. Membership alone confers no discretionary spending.
- Resignation forfeits leadership and any grant payable to the departing member. The last member can close an empty treasury. Otherwise they must explicitly vote and pay out remaining assets first.

To reconcile balances, include site stock, personal inventory, organization treasuries and any storehouse stock and building materials. A reservation is part of the treasury balance. Count each unit only once.
