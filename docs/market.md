# Local markets

Enable `institutions` in the experiment to permit voluntary contracts. An empty market has no orders, businesses, currency or mandatory exchange. Every listed price, wage, principal, payment and collateral is one physical unit. Only food, water and wood are supported.

## Opening a contract

An adult can escrow one owned unit at the current site. Each issuer can have one live contract. The two resources must differ. The listing expires after 24 simulation hours. The issuer may return to the site to cancel before another adult accepts. Cancellation and expiry each return the reserved item once.

| Posting | Reserved resource | Requested item | Counterparty action |
| --- | --- | --- | --- |
| `list_goods` | Sale item | Price | `buy` pays the price from inventory and receives the item |
| `post_job` | Wage | Harvest | `work` harvests one unit for the issuer and collects the wage |
| `lend` | Principal | Collateral | `borrow` deposits collateral and receives the principal |

Counterparties target the issuer ID. The engine verifies the site, deadline, action, available stock and ownership before settlement. Workers produce one harvested unit by removing it from finite local stock. The listing leaves natural resources available for other uses. When the source is exhausted, work fails and the wage stays reserved. The governance levy applies to personal gathering only. Contracted harvesting and wages are exempt. This difference may influence behavior in levy experiments.

## Loan settlement

Accepting a loan replaces the posted principal with collateral in escrow. Outstanding loans are visible only to their two parties. Each agent may owe one loan at a time. The borrower can `repay` the same quantity and kind of principal at the original site before 48 hours have elapsed since acceptance. The lender receives the principal and the borrower recovers the collateral. There is no interest or partial repayment. Neither party can cancel an accepted loan. At the deadline, default delivers only the collateral to the lender. The engine never debits a borrower automatically.

## Geography and evidence

A local board shows up to four rotating public offers plus personal commitments. New postings, acceptance, cancellation and repayment require presence at the site. Settlement credits the issuer even when away. This assumes instant delivery through escrow and makes travel costs asymmetric. An issuer's private inventory remains hidden.

The balance of a live contract is one `resource` while listed, or one `requested` unit when `borrower` is populated. Include that balance in conservation checks along with personal holdings, natural stock, common stores, building materials and organizational treasuries. Checkpoint restoration preserves deadlines. Expiry and default records have source `market` and outcome `applied`. They are system events and consume no model calls.
