# Daily and weekly evidence reports

The observer reads a committed run through its latest complete period. It does not invoke an inference provider, update the database or communicate with agents. It produces deterministic Markdown from the recorded evidence. Each report distinguishes observations, interpretation and a possible follow-up question.

## Time and scope

- Days cover ticks 1–24, 25–48 and so on. Weeks cover ticks 1–168, 169–336 and so on. Tick zero is the initial state.
- The observer fixes the cutoff when iteration starts. An incomplete final period produces no report. A complete period with no decisions still produces a report.
- Each report compares with the preceding period of the same length in that run. A dash means no comparison or no corresponding event. Change is current minus previous. The first report has no baseline.
- History must contain contiguous checkpoints from zero. Each event must match its checkpoint tick. A mismatch terminates the stream with an error. The observer holds one checkpoint and counters for two periods at a time.

## Evidence and limits

The table cites the first matching event per category and period by tick and actor. Inspect all events within the interval to audit totals. The same actor can have a system event and a decision at one tick. Use the event category and source to distinguish them. The resolution section shows the first example for each combination of rule and outcome.

- Decisions include model and routine turns. Rejected proposals and provider errors are distinct. Model usage counts logical requests, including failed requests, with reported tokens only. Unknown model names are grouped under unattributed.
- Elections count adopted election motions. A supporting ballot must close the motion to count as adoption. An opposing ballot that closes it indicates defeat. Member resignation and deadline expiry can end a motion separately. Election victories include reelection.
- Contract activity counts successful listings, employment, sales, borrowing, repayment and cancellation. Defaults and expiry come from market events. They do not increase decision counts. An agreement and its settlement can occur in different intervals.
- The message share divides accepted messages by all decisions, including rejections and failed requests. Differences can reflect scheduling, eligibility or inference availability. No causal conclusion follows from a change in this ratio.

No private prompts, communications or model summaries appear in these reports. Run identifiers, agent IDs, model names and institutional decisions may still be sensitive.

Use `python -m genesis digest RUN_ID --days 1` for daily reports or `--days 7` for weekly reports. The dashboard offers the same downloads after the first complete period.
