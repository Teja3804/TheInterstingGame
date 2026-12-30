**Attack on Member F’s weakest conclusion**

F’s weakest claim is that the loss-limit/contract-end bucket shows a **“replacement-quality problem”** because “the replacement under-performs the sold stock by only **−0.19%** at 20d.”

That is a sign error. The table says replacement-minus-sold for **loss limit or contract end** is **+0.19% at 20d (t +0.7)** — the replacement **beat** the sold stock, not underperformed it. So F’s “replacement-quality problem” is contradicted by the number F cites. The time-limit row is indeed **−0.12% at 20d**, but its t is only **−0.2** on **168 trades**, so it is not a strong leak either.

F also treats “mechanical non-rank exits close trades already in profit” as evidence of a leak. The averages do show profit at exit — loss-limit/contract-end **+1.39%**, time-limit **+5.45%** — but that is not enough. The direct tests of extending `max_hold` all fail or are flat: X047 **−0.17%/mo, t −1.7**; X048 **−0.11, t −1.1**; X049 **+0.01, t +0.1**; X051 **−0.13, t −1.3**. If the mechanical exits were a broad actionable leak, extending the hold should have shown it. It did not.

**What these results teach about why exits go wrong**

The exit engine is **not mainly closing too early**.

- **Rank faded is the dominant working bucket**: 5,018 trades, replacement beats sold by **+0.36 / +0.43 / +0.41%** at 5/10/20 sessions. The rank exit is doing its job.
- **Stop reached is also working**: 616 trades peaked at only **+1.62%**, closed at **−9.16%**, and kept falling **−0.47% at 20d**. These are broken trades, not premature stops.
- **Mechanical exits are small and mixed**: loss-limit/contract-end replacement is **+0.19**; time-limit is **−0.12**; left-ranking is **−0.08**. None is a large proven leak.
- The remaining unexplored levers are `confirm` and `unranked`. The left-ranking bucket has **+1.32% post-exit drift at 20d** and replacement-minus-sold **−0.08 (t −0.1)** on only **222 trades**, so immediate unranked exit may be slightly premature — but the evidence is weak.

```json
{"rule": {"unranked": 2}, "why": "Left-ranking bucket (222 trades) shows +1.32% post-exit drift at 20d and replacement-minus-sold -0.08 (t -0.1). Current unranked=1 closes immediately; test one extra evening without rank alone, not bundled with max_hold=21 as in X051."}
```

```json
{"rule": {"confirm": 2}, "why": "confirm is least explored and current confirm=1 closes on the first evening out of favour. This is a diagnostic test for single-evening rank-fade noise, not a likely winner: rank-faded replacement edge is already positive (+0.36/+0.43/+0.41), so expect little or negative."}
```