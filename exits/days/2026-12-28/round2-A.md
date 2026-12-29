**Attack on the weakest conclusion**

Member C concludes that "exits go wrong mainly when stop orders are hit too early" and proposes `{"rule": {"stop_atr": 4}, "why": "Wider stops reduce premature exits and let profitable trades run longer."` This is the weakest conclusion because the backtest statistics directly undermine it:

- The "stop reached" group (616 trades) exits at **-9.14%** from entry, and the stock **continues falling** -0.50% over the next 20 sessions. This shows stops are already hitting near troughs; widening the stop would likely turn the -9.14 into a larger loss (e.g., -12 or -15) without a corresponding gain in replacement advantage. The replacement-minus-sold after stops is already weak: **-0.28% at 5 sessions**, **+0.07% at 10/20 sessions**, far from the positive outperformance seen with rank-faded exits (+0.31 to +0.41 over 20d, t 4.6/4.1/3.1).
- The single backtest for stop distance is X029 (`stop_atr=2.5`), which is **tighter** than the current 3.0: it yields +2.09% a month but is **-0.05 against the current rule, t -0.4** (not significant, and slightly worse). There is **no data supporting stop_atr 4** being better; the existing stats show the current stop_atr 3 already produces the worst at-exit performance (-9.14) while the after-exit drift is negative. Proposing a wider stop ignores that the "damage" in the stop-reached category is not from "premature" exits but from the inherent difficulty of cutting losses in trending sessions, and wider stops would exacerbate the -9.14 into deeper losses without the replacement benefit to offset it.

**What the results teach about why exits go wrong**

The numbers reveal three systematic timing mismatches, not a single "sell too soon/fault":

1. **Stop-reached exits lock in losses near worst points.** At exit, the average is -9.14 from entry; 20 sessions later the stock is still -0.50. The replacement that follows starts weakly (-0.28 at 5d), meaning the exit itself is the primary pain point—we sell near the bottom, and the new candidate doesn't immediately fix the hole.
2. **Time-limit exits systematically give up larger gains.** Every time-limit exit closes at +5.59 from entry, while the best-case move from entry reaches +9.72%. The stock then drifts +0.75 over 20 sessions, but the replacement is flat (-0.18). The rule forces closures before the trade realizes its full alpha, and the swap mechanism cannot recover that gap.
3. **Rank-faded exits exit on declining model confidence, but replacements benefit.** These are the bulk (5017 of 7620). At exit, the trade has only +1.21 from entry, yet the replacement subsequently outperforms by +0.31 to +0.41 over 20d (t 4.6/4.1/3.1). The exit timing is "wrong" only in the sense that we exit too early on fading signals, surrendering the +1.21 at-exit gain and missing the subsequent swap advantage.

In short: exits go wrong when they **cut losses near troughs** (stop-reached), **lock in partial gains before full realization** (time-limit), or **exit on mild rank decline** (rank-faded), without adequately accounting for what the replacement will do next.

**Two new rules, following from the data**

The weakest conclusion shows that simply widening stops won't help—the real lever is in rank tolerance and time-conditioning. These proposals use the least-explored settings (`keep_rank`, `unranked`) and are grounded in the at-exit and post-exit statistics.

```json
{"rule": {"keep_rank": 0.5}, "why": "Rank-faded exits show +1.21% at-exit gain from entry, with replacements subsequently outperforming by +0.31 to +0.41 over 20 sessions (t 4.6/4.1/3.1). The current keep_rank of 0.65 closes trades too quickly on mild rank decline, forfeiting the observed recovery potential; lowering to 0.5 tolerates rank erosion, allowing the model's confidence to either rebound or rotate into a better candidate, capitalizing on the consistent swap advantage without increasing worst-case losses."}
```

```json
{"rule": {"unranked": 3}, "why": "Time-limit exits force closures at +5.59 from entry while best-case moves reach +9.72%, and the sold stock continues drifting +0.75 over 20 sessions while the replacement is flat -0.18%, indicating systematic giving up of alpha. Setting unranked to 3 requires three consecutive evenings without model rank before a trade closes, reducing premature time-limit exits in range-bound sessions and letting profitable runs complete, as the +9.72% best-case moves are currently being cut short by the unconditional time limit."}
```