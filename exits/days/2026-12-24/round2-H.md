Member J’s conclusion is the weakest, and the numbers contradict it directly.

- **“Stop reached trades keep falling after exit”**: stop-reached drift is **+0.24%** the next session (t = 1.2), **+0.19%** at 3 days, and **+0.08%** at 5 days. The stock rises immediately after we leave. It only turns negative after 10 days (−0.25, t = −0.6) and −0.33% at 20 days (t = −0.5), which is noise, not a persistent drop.
- **“The replacement underperforms”**: replacement minus sold after stop exits is −0.30% at 5 days (t = −0.8), then **+0.04%** at 10 days and −0.07% at 20 days. There is no meaningful, persistent underperformance.
- **“Sold at a loss trades tend to recover, so use loser_slack”**: sold-at-loss drift is +0.10% next day and +0.18% at 20 days (t = 0.7) — weak. The actual test of Member J’s fix, X014 (`loser_slack=0.2`), is **−0.35%/month vs the current rule, t = −2.6**. It is clearly worse.

So Member J has the direction backwards: stopped stocks do not keep falling right after exit, and giving losers more slack hurts performance.

---

### What these results teach about WHY exits go wrong

1. **It is not stop tightness.** Widening the stop from 3 to 4 ATR (X010: −0.02, t = −0.2) or to 4.5 ATR (X012: −0.04, t = −0.4) produces no meaningful gain. Stop exits are only 616 of 7,613 trades, and their post-exit drift is not significantly negative.

2. **Exits are generally early, but that is mostly harmless.** Post-exit drift is positive in nearly every bucket, and since 2024 it is uniformly positive (+0.24% to +0.71% over 20 days). However, the replacement edge (+0.28% to +0.44% over 5–20 days for all swaps) offsets most of that drift. The exit trigger itself is not the main leak.

3. **The real weakness is in exit buckets where drift is strong *and* replacement edge is weak.**  
   - “Left the ranking”: drift +1.06% at 20 days, replacement edge only +0.04%.  
   - “Loss limit or contract end”: drift +0.80% at 20 days, replacement edge only +0.07%.  
   By contrast, rank-faded exits drift only +0.29% at 20 days while the replacement adds +0.44%. We go wrong when we exit for non-rank reasons and the replacement cannot immediately capture the continued move.

4. **Waiting makes it worse, not better.** `confirm=2` (X013: −0.48, t = −2.2), `winner_slack=0.2` (X011: −0.36, t = −2.0), and `loser_slack=0.2` (X014: −0.35, t = −2.6) all underperform. We are not exiting too quickly on noise.

---

### New rules to test

The least-explored settings include `trail`, `max_hold`, `target_r`, and `keep_rank`. Given that winners peak at +6.10% and exit at +4.16% (giving back roughly a third of their best close), and that time-limit exits show strong replacement edge yet only 168 of 7,613 trades hit the current 20-session cap, I propose:

```json
{"rule": {"trail": 1.0}, "why": "Sold-at-profit trades peak at +6.10% and exit at +4.16%, surrendering about a third of their best close. A trailing stop of 1 unit of risk from the best close lets a winner run until it actually reverses from its peak, instead of closing purely on rank fade. This protects open profit on the exit side without widening the initial stop, which tests show does not help."}
```

```json
{"rule": {"max_hold": 10}, "why": "Only 168 of 7,613 exits hit the current 20-session cap, yet time-limit exits show strong replacement edge (+0.77% at 10 days) and positive post-exit drift. Cutting max_hold to 10 sessions forces more deterministic rotation into fresh candidates at a fixed horizon, capturing the replacement edge more often and reducing rank-fade exits that give back gains."}
```

These are backtest hypotheses, not promises; with 66 rules already tried, any improvement could still be luck.