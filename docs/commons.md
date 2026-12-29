# Voluntary storehouses

Set `"storehouses": true` in an experiment to enable these rules. The world starts with no proposals, buildings, or owners. Every operation is local and requires adulthood. Each site supports one pending proposal or completed storehouse. The rules below are a single experimental arrangement for shared property.

## Consent and production

An agent carrying at least two wood can `propose`. The proposal stays public at that site for 48 virtual hours. It makes no reservation or debit. The founder may `exit` to cancel. An expired proposal can be replaced. Its record may remain in the checkpoint until then.

A second agent must independently choose `join` before the deadline. Construction requires both adults to be present and able to pay. The engine debits two wood from the founder and one from the joining agent in the same transition. The new building accounts for three wood under `materials`. Both participants gain equal rights and the founder receives a settlement notice. A failed attempt changes no balances or memberships.

## Shared stock and ownership

Any local adult may subsequently `join` for free. The stock is a common pool. Each member may `deposit` or `withdraw` one food, water or wood per action, regardless of who contributed it. Materials used for construction are separate from stock. Only these two actions take a `resource` argument. No storehouse action takes a target.

An owner who chooses `exit` leaves their share to remaining owners. The final owner must empty the stock before exiting. That exit dismantles the building and recovers all three wood, preventing stranded stock or materials.

## Evidence

The local view reports public terms, construction status, stock, membership count and the viewer's own membership. No participant sees another's inventory. Compare `institution_before` and `institution_after` on each storehouse event to identify proposals, ratification, ownership changes, transfers and closure. To check conservation, sum personal inventories, construction materials and deposited stock separately for each resource. Include natural stocks and consumption when examining other actions.
