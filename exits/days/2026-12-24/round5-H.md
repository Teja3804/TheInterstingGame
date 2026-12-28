**Weakest conclusion: Member D’s claim that the stop is too tight.**

Member D argues that `stop_atr` orders are too tight, causing early stop-outs that lock in deep losses, and that widening the stop (or adding loser slack) would fix it. The backtests do not support this:

- `stop_atr = 4` (X010): −0.02%/month vs current, t = −0.2  
- `stop_atr = 4.5` (X012): −0.04%/month vs current, t = −0.4  
- `stop_atr = 5` (X015): −0.05%/month vs current, t = −0.4  

All three are flat or slightly worse than the current `stop_atr = 3`, and none improve in any sub-period (2012‑2015, 2016‑2019, 2020‑2023, since 2024).

The post-exit evidence runs the wrong way for D’s story. Stop-reached trades do **not** keep falling after we leave them: **+0.24%** at 1 day, **+0.19%** at 3 days, **+0.08%** at 5 days. The move turns negative only at 10 days (−0.25, t = −0.6) and 20 days (−0.33, t = −0.5), which is noise. The replacement after a stop does not persistently underperform either: −0.30% at 5 days (t = −0.8), +0.04% at 10 days, −0.07% at 20 days.

Finally, the direct test of the proposed remedy for losers, `loser_slack = 0.2` (X014), is **−0.35%/month vs current, t = −2.6**. It is clearly worse. Sold-at-loss drift is weak (+0.10% next day, +0.18% at 20 days, t = 0.7), so there is little recovery to capture by giving losers more room.

---

**What the results teach about WHY exits go wrong**

1. **Most exits are early, not late.** Nearly every bucket shows positive drift after exit, and the drift is stronger since 2024 (+0.24, +0.28, +0.27, +0.25, +0.46, +0.71). We sell while the stock is still moving in our favor.
2. **The rotation already captures that drift.** Replacement-minus-sold is positive for most swap types (+0.28/+0.35/+0.32 overall; +0.35/+0.43/+0.44 for rank faded). A sold stock rising after exit is not proof of a bad exit if the replacement does at least as well.
3. **The only structural drag is the stop bucket, and it is not fixable by widening.** Stop-reached trades exit at −9.15% from entry (at worst = at exit), and the replacement fails to make up for it (−0.30% at 5 days, −0.07% at 20 days). But widening the stop does not improve overall performance; it only changes where the loss is taken.
4. **Rank-faded exits are neutral, not wrong.** The largest bucket (5,015 trades) has roughly zero post-exit drift (+0.01, −0.01, +0.01…). The signal decayed and the stock went sideways; that is not an exit error.
5. **Delaying exits does not pay.** Tests of `confirm`, `winner_slack`, `loser_slack`, `max_hold`, `target_r`, and `trail` are all flat or negative (e.g., X011 −0.36, X013 −0.48, X014 −0.35, X018 −0.25, X024 −0.07, X016 −0.04, X017 −0.06). The positive post-exit drift is not exploitable by simply holding longer within this framework.

---

**Proposed new rules**

The results say nothing is left to gain from these exit settings. Every single-parameter change tested so far is flat or worse, and 77 rules have already been tried on the same years. I propose **no new rules**; the current exit specification should remain the baseline unless a fundamentally different idea outside these settings is tested.