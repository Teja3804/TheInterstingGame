**Attack on Member F's weakest conclusion**

Member F concludes: *"exits go wrong mainly because they are closed too early—either by stop-losses that are hit before the stock can recover, or by rank-/time-based rules that lock in losses before the post-exit rebound materialises. Extending the holding window and giving winners a defined profit-taking level addresses the root cause."*

The numbers directly contradict this. Key refutations:

- **`max_hold=21` + `target_r=1.5` (X048) loses −0.11%/month, *t* −1.1 vs current.**  
  `max_hold=21, stop_atr=3.5` (X049) is flat +0.01, *t* +0.1.  
  `max_hold=21, unranked=3` (X051) loses −0.13, *t* −1.3.  
  `swap_lead=0` (X050) is exactly +0.00. None of the longer‑hold or profit‑target tests beat the current rule; the “root cause” fix is not demonstrated.

- **Stop‑reached (616 trades):** These 616 trades peaked at only **+1.62%**, closed at **−9.16%** (the worst point of the trade), and kept falling **−0.47% at 20d**. They were not stopped too early; they were stopped at the bottom of names that never recover. Widening the stop (`stop_atr=3.5`) was tested and was flat, so stop distance is not the lever.

- **Time‑limit (168 trades):** Exit with **+0.86% drift at 20d**, but the replacement underperforms the sold stock by **−0.12 at 20d**, meaning holding those trades instead of exiting would destroy roughly **+0.98% expected value**. Not a free lunch.

- **Loss limit / contract end (1,597 trades):** Exit at an average **+1.39% profit** (not a loss!), +0.84% drift at 20d, but replacement adds only **+0.19%**. The “locking in losses” claim is contradicted by the positive exit average.

- **Sold at a profit (4,147 trades):** +0.54% drift at 20d, and the replacement matches exactly at **+0.54%**. There is no uncompensated drift from closing winners.

- **Rank faded (5,018 trades):** The dominant bucket. Replacement beats the sold stock by **+0.36/+0.43/+0.41** at 5/10/20 sessions. The core rank rotation is working; the “too early” narrative ignores this largest path.

**What these results teach about WHY exits go wrong**

1. **The core rank rotation is the primary exit mechanism.** “Rank faded” is 66% of all exits (5,018/7,621) and its replacement consistently outperforms the sold stock. Exits are not “too early” on the whole; the model’s ranking provides timely, high-quality exits.
2. **Non‑rank exits (time‑limit, loss‑limit/contract‑end) do have post‑exit drift, but the original exits were already profitable.** Time‑limit exits average +5.45% at exit; loss‑limit/contract‑end average +1.39% at exit. The leak is not “locking in losses” but rather that the replacement cannot fully capture the modest drift that remains.
3. **Stop‑reached exits select structurally broken names.** These trades peak at +1.62% and continue down −0.47 at 20d. Widening stops does not improve quality—this is a selection problem, not an exit‑timing lever.
4. **Winner exits show no uncompensated drift.** Replacement matches sold‑at‑profit drift exactly, so closing winners is not the leak.
5. **Improvement opportunities lie in optimizing the rank‑faded path and tuning non‑rank parameters (trail, swap_lead, confirm) rather than blanket extending holds or adding profit targets.**

---

**Proposed new rules (following from the insights above)**  
*(Both are within tested parameter ranges; combinations count as new rules.)*

```json
{
  "rule": {
    "swap_lead": 0.3
  },
  "why": "Rank-faded exits (5,018 trades) show the replacement beating the sold stock by +0.36/+0.43/+0.41 at 5/10/20 sessions. Setting swap_lead=0.3 keeps a fading stock only when a free candidate ranks at least 0.3 better, improving capture of post-exit drift by avoiding premature replacement while still allowing rotation into stronger candidates."
}
```

```json
{
  "rule": {
    "trail": 1.5
  },
  "why": "Non-rank exit buckets (time-limit: 168 trades; loss-limit/contract-end: 1,597 trades) have +0.84 to +0.86% drift at 20d but replacement adds only +0.19%, leaving upside un-captured. A trail of 1.5 units of risk from the best close lets winners give back limited risk before exit, capturing some post-exit upside without the -0.12 replacement underperformance seen in time-limit holds, and without over-extending hold time."
}
```