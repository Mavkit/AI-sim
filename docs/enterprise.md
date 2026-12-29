# Treasury-funded orders

With `institutions` enabled, an enterprise may trade after ratification and an election. Its local leader can post one order at a time. Posting moves one unreserved treasury unit into escrow. Pending and approved grants remain protected. The order can be fulfilled by any adult at the enterprise site except its original author. Membership is optional.

| Action | Escrowed resource | Requested resource |
|---|---|---|
| `hire` | One unit of wages | One unit harvested from the site directly into the treasury |
| `vend` | One sale unit | One payment unit from the buyer's inventory into the treasury |

Both actions require `organization`, `resource` and `requested`. Resources must differ. A hire requires local stock both at posting and settlement. Contract harvest is enterprise output and incurs no personal gathering levy. A sale is possible only if the buyer can pay at settlement.

`fulfill` takes an organization ID. The engine verifies both sides, credits the enterprise, pays the participant from escrow, and closes the order in one transition. A second claimant cannot settle it again. A leadership change preserves the order. Only the current local leader may `retract` it, and the last member cannot resign with a live order. Retraction and automatic expiry at hour 24 return escrow to the enterprise treasury.

For conservation checks, count exactly one unit of each outstanding order's `resource` in addition to treasury balances, site stocks, personal inventories and other holdings. An order does not reserve its requested item. The event log records the order and organization before and after expiry.
