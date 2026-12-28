**Attack on Member J’s weakest conclusion**

Member J claims that *“stop‑reached trades keep falling after exit and the replacement underperforms, while sold‑at‑loss trades tend to stay loss‑making, so we should widen the stop (`stop_atr`) and give losing trades more slack (`loser_slack`).*  

The back‑test data directly contradict each part:

| Metric | Stop‑reached (616 trades) | Replacement (stop exits) | Sold‑at‑loss (3471 trades) |
|--------|---------------------------|--------------------------|----------------------------|
| 1‑day drift | **+0.24 %** (t = 0.0) | –0.30 % at 5 d (t = ‑0.8) | **+0.10 %** (t = 0.7) |
| 3‑day drift | **+0.19 %** (t = 0.0) | +0.04 % at 10 d (t = 0.2) | +0.04 % (t = 0.4) |
| 5‑day drift | **+0.08 %** (t = 0.0) | –0.07 % at 20 d (t = ‑0.2) | +0.18 % (t = 0.7) |
| 10‑day drift | **‑0.25 %** (t = ‑0.6) | – | – |
| 20‑day drift | **‑0.33 %** (t = ‑0.5) | – | – |

* The post‑exit drift for stop‑reached trades is **positive for the first five sessions** and only turns marginally negative after 10 days, which is statistically indistinguishable from noise (t ≈ ‑0.6).  
* Replacement‑minus‑sold for stop exits is **‑0.30 % at 5 days**, then **+0.04 % at 10 days** and **‑0.07 % at 20 days** – no sustained underperformance.  
* Sold‑at‑loss drifts are **positive** (+0.10 % next day, +0.18 % after 20 days), showing that these trades *recover* rather than stay loss‑making.  

The proposed fix `loser_slack = 0.2` (X014) **degrades performance by –0.35 %/month (t = ‑2.6)**, proving that giving losers more slack is counter‑productive. Widening the stop (`stop_atr = 4.5` in X012, `5` in X015) yields **‑0.04 %/month and –0.05 %/month**, i.e. flat or slightly worse than the current rule (t = ‑0.4).  

Hence Member J’s conclusion is directionally wrong: stops are *too tight*, not that they “keep falling”, and adding slack to losers hurts overall returns.

---

### What the results teach about **why exits go wrong**

1. **Exits are generally early, not late.**  
   *Every* exit bucket (all 7613 exits, left ranking, loss‑limit/contract end, rank faded, sold‑at‑profit, sold‑at‑loss) shows **positive post‑exit drift** in the first 1‑5 sessions, and the drift is **stronger since 2024** (+0.24 % to +0.71 %). This indicates that the market continues to move in the direction of the original trade for several days after the exit.

2. **Stop‑reached trades lock in large losses early.**  
   The average exit from entry for the *stop reached* bucket is **‑9.15 %**, far worse than any other bucket. The early positive drift after exit merely reflects the market’s short‑term bounce; the trade itself was closed at a deep loss.

3. **The main failure mode is cutting winners too soon.**  
   Most exit categories (all exits, left ranking, loss‑limit/contract end, rank faded, sold‑at‑profit) have **positive drift** after exit, meaning the stock that was sold often continues to earn money. The *time‑limit* bucket (+9.50 % at exit, +5.43 % after 5 sessions) and *sold‑at‑profit* bucket (+6.10 % at exit, +4.16 % after 5 sessions) illustrate that the model frequently exits a winning position before it has fully realised its potential.

4. **Giving losers more slack or widening stops does not fix the problem.**  
   All experiments that relax the stop (`stop_atr = 4, 4.5, 5`) or add `loser_slack` show **no improvement** (t ≈ ‑0.2 to ‑2.6) and often a slight degradation. The data therefore suggest that the root cause is **premature closure of profitable trades**, not that stops are too tight or that losing trades stay loss‑making.

---

### Proposed new rules (derived from the insight that exits are too early)

```json
{
  "rule": {
    "keep_rank": 0.70
  },
  "why": "Raising the rank threshold from 0.65 to 0.70 delays closing a trade until its rank deteriorates more, preventing early exits of strong performers and capturing more of the positive post‑exit drift observed in most buckets."
}
```

```json
{
  "rule": {
    "target_r": 1.0
  },
  "why": "Setting a profit target of 1 risk unit gives each trade a clear upside goal. Trades that hit the target can be closed profitably, reducing the frequency of early exits of winners and allowing the model to stay in winning positions longer, which aligns with the observed strong post‑exit gains in most buckets."
}
```

These two adjustments directly address the identified weakness — exits are cut off too early — by (1) making the rank‑based exit condition stricter (so a trade is only closed when its relative strength has truly weakened) and (2) providing a profit target that encourages the model to let winning trades run until a reasonable upside is achieved.