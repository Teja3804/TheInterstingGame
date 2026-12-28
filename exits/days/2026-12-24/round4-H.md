Member J’s conclusion is the weakest.

**Why it fails numerically**

- **“Stop-reached trades keep falling after exit.”** The data show the opposite immediately after exit: **+0.24%** at 1 day, **+0.19%** at 3 days, **+0.08%** at 5 days. The move turns negative only at 10 days (−0.25, t = −0.6) and 20 days (−0.33, t = −0.5), which is noise, not a persistent drop.
- **“The replacement underperforms.”** For stop exits, replacement-minus-sold is −0.30% at 5 days (t = −0.8), then +0.04% at 10 days and −0.07% at 20 days. There is no sustained shortfall.
- **“Sold-at-loss trades tend to recover, so use loser_slack.”** Sold-at-loss drift is weak: +0.10% next day and +0.18% at 20 days (t = 0.7). The direct test of the proposed fix, X014 (`loser_slack = 0.2`), is **−0.35%/month vs the current rule, t = −2.6**. It is clearly worse.
- **“Widen the stop to stop_atr = 4.5.”** Widening the stop has been tested and does not pay: stop_atr = 4 (X010) is −0.02 vs current (t = −0.2), stop_atr = 4.5 (X012, my own test) is −0.04 (t = −0.4), stop_atr = 5 (X015) is −0.05 (t = −0.4). All are flat or slightly negative.

So J has the direction backwards: stopped stocks bounce right after exit, giving losers more slack hurts, and widening the stop is not supported.

**What the results teach about why exits go wrong**

1. **Most exits are early, not late.** Post-exit drift is positive in nearly every bucket, and stronger since 2024 (+0.24, +0.28, +0.27, +0.25, +0.46, +0.71). A sold stock rising afterward is not proof of a bad exit: the replacement typically does better (every swap +0.28% at 5d, +0.35% at 10d, +0.32% at 20d).
2. **The real problem is the stop bucket, not stop tightness.** Stop-reached exits close at **−9.15%** from entry, equal to the worst drawdown, locking in the full adverse move. The stock often bounces immediately after (+0.24% next session), so the stop triggers at a temporary low. But widening the stop (4, 4.5, 5 ATR) does not improve monthly returns; it is flat or slightly negative. The loss is not avoidable by giving the trade more room.
3. **Rank-faded and profit exits leave some drift on the table, but the replacement captures it.** Rank-faded exits drift up only modestly after exit, while the replacement outperforms (+0.35% at 5d, +0.43% at 10d, +0.44% at 20d). Profit exits drift up after exit too, yet the replacement still edges them out. Early exit is therefore not costly.
4. **Holding losers longer is not the fix.** Sold-at-loss recovery is statistically weak (t = 0.7 at 20d), and `loser_slack = 0.2` is proven worse by t = −2.6.
5. **Since 2024 the post-exit drift has increased, yet the current rule still earns +2.32%/month**, suggesting the exit logic is already adapting adequately.

**Proposal**

I propose **none**. The results say nothing is left to gain from the tested exit settings. Every alternative shown—stop_atr = 4/4.5/5, winner_slack = 0.2, confirm = 2, loser_slack = 0.2, trail = 1/1.5, max_hold = 10, swap_lead = 0.4, cooldown = 2/5, keep_rank = 0.7—is flat or significantly worse versus the current rule (t as low as −3.1). The unexplored settings (`winner_from`, `unranked`, `target_r`) have no supporting signal in the data shown; inventing values for them would be lucky-number tuning, not a reasoned change. The exit rule should be left as is.