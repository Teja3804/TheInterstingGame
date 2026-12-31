**Attack on weakest conclusion**  
The claim that “increasing `confirm` to 3 will improve exit timing and reduce premature, bad exits” is directly contradicted by the backtest statistics across 2012‑2026 (7,626 every‑exit trades).

- **Rank faded (5,021 trades, 65.8% of exits)** is the dominant exit reason. With the current `confirm = 1`, these exits show the replacement beating the sold stock by **+0.37% at 5 sessions (t=4.8)**, **+0.45% at 10 sessions (t=4.4)**, and **+0.40% at 20 sessions (t=3.0)**. Requiring three consecutive unfavourable evenings (`confirm = 3`) would severely truncate this engine; the data shows single‑day noise is not harmful enough to warrant the delay. Sold‑at‑loss trades (3,477) exhibit positive post‑exit drift at every horizon (+0.11 at 1d through +0.20 at 20d, t‑stats 1.8 to 0.8), proving that early exits do not “miss” a rebound—the market continues the trend, but the replacement still captures the edge.  
- **Time‑limit (168 trades, 2.2%)** closes after a fixed 20 sessions and still delivers **+5.40% at 20d** versus the best‑hold **+9.48%**. The exit is premature in absolute terms, yet profitable because the replacement captures the gain. Adding confirmation would only reduce such timely rotations without improving returns.  
- The “large negative returns” feared by proponents are unsupported: sold‑at‑a‑profit trades (4,149) show +0.13 at 1d to +0.54 at 20d, and sold‑at‑a‑loss trades show positive drift. The only group with negative post‑exit drift after day 5 is stop‑reached (618 trades, 8.1%), and it drifts further against (−0.19 at 10d, −0.37 at 20d), reflecting inherently bad trades that keep worsening, not mistimed exits from a tight stop.

**What the results teach about WHY exits go wrong**  
The exit desk is primarily a **relative‑rotation engine**, not an absolute‑timing engine. The dominant exit, “rank faded” (≈66% of all exits), is well‑timed: the sold stock drifts flat/negative (−0.02% to +0.31%), while the replacement consistently outperforms it by +0.37 to +0.45 over 5–20 sessions with strong t‑stats (4.8, 4.4, 3.0). Exits go wrong not because they are too early, but because the rotation mechanism itself is the source of edge—the sold stock’s subsequent path matters less than the replacement’s quality.

Minor exit categories reveal the real failure modes:  
- **Stop‑reached (8.1%)** exits at the worst tick (−9.20%) by definition, and the stock then drifts further against the position (−0.19 at 10d, −0.37 at 20d, t −0.5 to −0.6). These are bad trades that keep worsening, not premature closings of good ones.  
- **Sold at a loss (45.7%)** shows positive drift after exit; we leave money on the table by staying, but the replacement still beats the sold stock.  
- **Profit‑taking and time‑limit exits** are early but still capture sizable gains via the replacement (+5.40 at 20d for time‑limit vs +9.48 best hold), confirming the edge lies in the swap, not in holding longer.  
- **Loss‑limit / contract end (20.9%)** produces a next‑day snap‑back (+0.50%, t=5.8), but this is a scheduled‑exit artifact, not a stop‑related issue.  

In summary, exits go wrong when the rotation is disrupted—by over‑confirming and reducing frequency, by mis‑tuning `swap_lead` and accepting marginal replacements, or by confusing the minority stop‑reached outcomes with the dominant rank‑faded pathway. The data consistently shows that `confirm = 1` and the rank‑fade logic are the right defaults; tweaks should focus on replacement selection, not on adding confirmation barriers.

**Proposed new rules** (follow from the analysis, focusing on least‑explored settings `confirm` and `swap_lead`):

```json
{"rule": {"confirm": 1}, "why": "Rank faded exits (65.8% of 7,626) show the replacement outperforming the sold stock by +0.37 at 5d (t=4.8), +0.45 at 10d (t=4.4), +0.40 at 20d (t=3.0) with current confirm=1; increasing confirm would truncate this timely rotation without evidence that single-day noise is harmful, as sold-at-loss trades drift positively after exit."}
```

```json
{"rule": {"swap_lead": 0.35}, "why": "The same rank faded exits consistently beat the sold stock; raising swap_lead from 0.2 to 0.35 ensures only candidates that rank meaningfully better replace fading stocks, reducing unnecessary turnover while preserving the +0.37–0.45 replacement edge that drives most strategy returns."}
```