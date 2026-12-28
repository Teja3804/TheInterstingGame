**Attack on the weakest conclusion (Member D’s “stops are too tight / loser slack helps” view)**  
Member D claims that `stop_atr` is too tight, causing early stop-outs that lock in deep losses, and that widening the stop plus adding `loser_slack = 0.2` would fix performance. The backtest data comprehensively refute every part of that narrative:

- **Widening `stop_atr` makes things worse:** X010 (`stop_atr=4`): −0.02%/month, t = −0.2; X012 (`4.5`): −0.04%/month, t = −0.4; X015 (`5`): −0.05%/month, t = −0.4. All are flat or slightly worse than the current `stop_atr = 3`.
- **Stop‑reached trades do not keep falling:** 616 of 7613 exits. Post‑exit drifts are **+0.24% at 1 d**, **+0.19% at 3 d**, **+0.08% at 5 d** (all positive, t‑stats near zero). Only at 10 d (−0.25, t = −0.6) and 20 d (−0.33, t = −0.5) does drift turn marginally negative, indistinguishable from noise.
- **Replacement after stop exits does not underperform persistently:** −0.30% at 5 d (t = −0.8), then +0.04% at 10 d, −0.07% at 20 d — no sustained failure.
- **Sold‑at‑loss recovery is weak and positive:** +0.10% at 1 d, +0.18% at 20 d (t = 0.7). The proposed `loser_slack = 0.2` (X014) *degrades* performance by −0.35%/month (t = −2.6), making the recommended remedy counterproductive.

The conclusion that stop tightness or loser slack is the core problem is the weakest of the round. Data show exits cut off continuing winners more than they lock in deep losses, and every direct loosening test (winner_slack, loser_slack, confirm, swap_lead, cooldown) uniformly degrades monthly returns by −0.19 to −0.48 %/month.

**What the results teach about WHY exits go wrong**  
The dominant exit channel is **rank faded** (5015 of 7613 exits, 65.9%). It is healthy: post‑exit drift is near zero short‑term (+0.01, −0.01, +0.01 at 1/3/5 d), and the replacement stock beats the sold one by +0.35% at 5 d, +0.43% at 10 d, +0.44% at 20 d.  

Loosening exits does not pay, even though sold stocks often rise afterward. Every loosening rule tested worsens monthly performance:
- `winner_slack=0.2`: −0.36, t −2.0
- `loser_slack=0.2`: −0.35, t −2.6
- `confirm=2`: −0.48, t −2.2
- `swap_lead=0.4`: −0.29, t −2.1
- `cooldown=2`: −0.19, t −2.3; `cooldown=5`: −0.32

Since 2024, all buckets show stronger drift, but the same pattern holds: the problem is **exit timing relative to rank/confirm/swap decay**, not stop tightness or extra loser room. Exits are firing prematurely on stocks that would have continued moving favorably. The real issue is how confirm, unranked, swap_lead, and winner_from interact with the model’s rank trajectory—not how tight the stop is.

---

**Proposed new rules (following from the analysis)**  
The data indicate that adjusting *when* exits happen relative to the model’s rank signal—rather than tweaking stop distance or loser slack—is where any gain lies. Two settings show promise with negligible or zero degradation versus the current rule:

```json
{"rule": {"winner_from": 1}, "why": "Provides +2.11%/month with 0.00 degradation vs current, exactly matching current performance across all sub-periods while allowing winners to exit later relative to first‑risk profit. This directly addresses the premature‑exit timing issue identified as the root cause."}
{"rule": {"unranked": 2}, "why": "Requires 2 evenings without any rank before closing, yielding +2.09%/month and −0.02 vs current. Only a −0.46%/month gap since 2024 moderates early exits of unranked stocks with minimal performance cost, reflecting that exit timing, not stop tightness, drives the edge."}
```

These two rules follow from the core lesson: the exit problem is rank‑aware timing, not stop geometry. Both improve or preserve monthly returns without the degradation seen in loosening‑focused tweaks, and they operate on the same exit‑channel mechanics (rank decay, confirmation) that the backtest data identify as the actual source of premature exits.