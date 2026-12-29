# Local social interactions

Agents begin without contacts or commitments. Each successful interaction increments both contact counts. Both participants must share a site at execution. The recipient sees the sender ID, place, hour, action and its public terms. Only the addressee receives a message. Decision summaries, appraisals, plans and personal goals stay private unless the speaker chooses to express them in the message.

## Barter protocol

Ari offers Bea one food for one water. An offer transfers nothing.

```json
{"action":"offer","target":"a002","resource":"food","requested":"water","summary":"Propose exchanging a ration for water"}
```

Bea can accept by addressing the proposer, decline with the same target, or ignore the offer.

```json
{"action":"accept","target":"a001","summary":"Exchange water for a ration"}
```

Each proposer can have one active offer per recipient. Distinct goods are required. Offers expire at the start of hour *t* + 48. Expired entries can be overwritten. A proposer must have the good when offering it, but can use it elsewhere while the proposal is open. Acceptance checks both inventories again and settles both sides together. Insufficient stock leaves both inventories and the proposal unchanged. Successful settlement and explicit refusal each close the proposal. Refusal carries no automatic penalty. Gifts remain separate unilateral transfers.

## Interpreting social measurements

Trust and affinity run from −100 to 100, starting at zero on first contact. The agent can include a private appraisal of its partner using `attitude`. A warm appraisal increases trust by 4–6 and affinity by 5–7, scaled by the actor's trust and empathy traits respectively. A cold one decreases them by the same amounts. Neutral or absent appraisals have no effect. The recipient never imports the actor's opinion. Receiving a gift adds 5 trust and 7 affinity toward the giver. Completing barter adds 7 trust and 3 affinity in both directions. These effects add before clamping.

The observer classifies friendship when both scores in both directions reach at least 15, and rivalry when all four reach at most −15. Labels can disappear as scores change. They are experimental indicators defined by the chosen thresholds. Neutral conversation alone cannot force either outcome. An agent sees only its own judgments about visible peers. Context includes up to six pending local offers ordered by earliest expiration, then peer ID, and up to six local bonds prioritizing these offers and recent contact. The checkpoint preserves the full set.
