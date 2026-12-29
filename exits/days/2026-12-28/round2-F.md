Member H’s weakest conclusion is that a faster winner exit is “the untested direction” and that stop-reached is “not the main error.”

- **Faster winner exit was tested and lost.** X031 (member H) used `winner_slack=-0.2`, which is exactly a faster winner exit (negative = sooner). It returned **+1.93% a month vs the current +2.67%**, t **-1.5**, and worst fall **26% vs 24%**. The direction H wants was already tried and underperformed.
- **Stop-reached is a concentrated leak.** Stop-reached exits close at **-9.14%** from entry while the best from entry was only **+1.58%**; the stock keeps falling afterward (**-0.50%** at 20 sessions) and replacements after stops start weakly (**-0.28%** at 5 sessions). That is not a non-error.

What the results teach about **why exits go wrong**:

1. **Exits are not systematically too early.** Sold stocks drift up after exit on average (**+0.35%** at 20 sessions for all exits; **+0.73%** since 2024). “Selling winners too soon” is not the main leak.
2. **Stop losses crystallize the worst point.** Stop-reached trades exit at **-9.14%** (the worst from entry; best was +1.58%) into a continuing decline, and replacements after stops do not immediately compensate. Tighter stop (`stop_atr=2.5`) was tested and did not improve monthly return (**-0.05 vs current, t -0.4**), so stop width is not the fix.
3. **Time-limit and loss-limit exits sell into modest drift, but the replacement fails to add value.** After those exits the sold stock drifts up (**+0.75%** and **+0.69%** at 20 sessions), while replacement-minus-sold is flat or negative (**+0.08%** and **-0.18%** at 20 sessions). The exit price is not the primary problem; the post-exit rotation is weak.
4. **Rank-faded exits work as intended.** They are the largest group (5,017) and replacements beat the sold stock by **+0.41%** at 20 sessions. The edge is in rotating out of fading names, not in holding them.

I will propose **one** new rule. I will not propose a second: the three recent exit-timing tests (`stop_atr=2.5`, `loser_slack=-0.1`, `winner_slack=-0.2`) all underperformed the current rule with negative t-stats, so there is no evidence for another exit-parameter tweak. The remaining unexplored settings lack a directional signal from the data.

```json
{"rule": {"keep_rank": 0.7}, "why": "Rank-faded exits are the bulk of trades (5,017) and replacements outperform the sold stock by +0.41% over 20 sessions, so the edge is in exiting fading names sooner and rotating into higher-ranked candidates. Raising keep_rank from 0.65 to 0.70 closes longs earlier when rank falls and shorts earlier when rank rises, capturing more of that replacement edge instead of tolerating decline."}
```