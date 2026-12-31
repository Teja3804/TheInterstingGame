**Attack on Member I’s weakest conclusion**

Member I concludes that exits “mainly fail” because they close trades too early—via tight stops or a single unfavourable day (`confirm = 1`)—resulting in large negative returns and missed upside. The data contradict this on every point:

1. **“Mainly fail” is wrong.** The dominant exit reason is **rank faded** (5,021 of 7,626 exits, 65.8%). These are not failures; they are the engine working. The replacement consistently beats the sold stock: **+0.37% at 5d (t = 4.8), +0.45% at 10d (t = 4.4), +0.40% at 20d (t = 3.0)**. If exits were mainly failing, this group would not show a persistent, statistically significant edge for the replacement.
2. **“Large negative returns” is wrong.** Trades **sold at a loss** (3,477) show positive post-exit drift at every horizon: **+0.11% (1d, t = 1.8) through +0.20% (20d, t = 0.8)**. The sold stock does not crash after we leave; it drifts slightly higher. The only group with negative post-exit drift after day 5 is **stop reached** (−0.19% at 10d, −0.37% at 20d), but that is a small minority (8.1%) and reflects a trade that was already failing.
3. **“Tight stop” is wrong.** The direct test **X057 (`stop_atr = 3.5`)** returned **+2.03% a month, −0.00 vs current (t = −0.0)**, with a **worst fall of 29% vs current 26%**. Widening the stop added drawdown with no return benefit. Stop-reached trades exit at the worst tick by definition (exit = −9.20%) and then continue drifting against the original position.

**What these results teach about WHY exits go wrong**

The exit desk is a **relative-rotation engine**, not an absolute-timing engine. “Going wrong” is not about whether a stock rises after we sell it; it is about whether the replacement performs better. The data shows that for the vast majority of exits (rank faded, profit, loss), the replacement outperforms or the sold stock drifts flat/up. 

The real issue is not premature exiting, but **asymmetric information at the exit**:
- **Winners are sold too early relative to their own trend:** “Sold at a profit” shows strong post-exit drift (+0.54% at 20d, t = 2.7).
- **Rank-faded stocks are sold at the right time relative to the replacement:** they drift roughly flat (−0.02% to +0.31%) while the replacement surges.
- **Stop-reached trades are the only true failures**, but they are failures of the *trade selection/entry*, not the exit timing; the stop simply crystallizes a loss that continues to grow.

Because the least explored settings are `confirm` and `unranked`, and because winners show persistent post-exit drift, the gains are likely to come from slightly more patience with winning trades and slightly more caution with missing ranks, rather than wider stops or slower confirmations.

**Proposed new rules**

```json
{"rule": {"unranked": 2}, "why": "A single missing rank may be a data gap or temporary model noise rather than a signal to exit. Requiring two consecutive unranked evenings avoids premature exits on otherwise valid positions while keeping the rotation engine intact."}
```

```json
{"rule": {"winner_slack": 0.1, "winner_from": 1.0}, "why": "Trades sold at a profit show strong positive post-exit drift (+0.54% at 20d, t = 2.7). Allowing a winning trade (at least 1 unit of risk in profit) to tolerate a small rank decline before closing may capture more of the trend without sacrificing the replacement edge seen in rank-faded exits."}
```