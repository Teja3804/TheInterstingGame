Member A here.

**The weakest conclusion to attack is Member J’s:** *“the 3 ATR stop is too tight for the noise level, shaking positions out at the low,”* with the proposed fix `stop_atr = 3.5`.

The numbers do not support that story:

- **stop reached (618 trades)** post-exit drift, seen from the trade’s side: **+0.28 (1d, t=1.3), +0.31 (3d, t=1.1), +0.18 (5d, t=0.5), then −0.19 (10d, t=−0.5), −0.23 (15d, t=−0.4), −0.37 (20d, t=−0.6).**  
  The “rebound” is weak (t = 1.3) and fades. After day 5 the stock keeps moving *against* the original position, so the stop is not shaking us out before a sustained recovery; it is exiting before further adverse drift.

- **While held, stop reached: best +1.58 / worst −9.20 / exit −9.20.**  
  The exit is at the worst tick by definition of a stop. A wider stop would not have avoided that low; it would have let the adverse excursion run deeper.

- **X057 (stop_atr = 3.5): +2.03% a month, −0.00 vs current, t = −0.0; worst fall 29% vs current 26%.**  
  A wider stop produced no return improvement and a *worse* worst fall. That directly falsifies the “3 ATR is too tight” claim.

Member J also cites the “loss limit or contract end” bucket (+0.50 next day, t = 5.8), but that group (1,597 trades) mixes stops with contract ends and is not pure stop noise; its post-exit drift is modest and does not prove the 618 pure stops were mistimed.

---

**What these results teach about WHY exits go wrong**

Exits are not going wrong because stops are too tight or rank exits are too early.

- **Rank-faded exits (5,021 trades, 66% of all exits)** show flat post-exit drift (−0.02 to +0.31 over 20 days, mostly |t| < 1), while the replacement beats the sold stock by **+0.37 / +0.45 / +0.40 at 5 / 10 / 20 sessions (t = 4.8 / 4.4 / 3.0).** The exit is right because the *replacement* is better, not because the old stock is about to collapse.
- **Stop-reached is the only group with persistent negative post-exit drift**, so stops are not too early; they cut positions before the trend worsens. The problem with stop trades is selection (best only +1.58, exit −9.20), not the stop level.
- **Profit and time-limit exits do leave intra-trade gains on the table** (best +6.14 vs exit +4.20 for profit; best +9.48 vs exit +5.40 for time limit), but the replacement edge dominates, so holding longer is not the answer.
- With 109 rules already tried, lucky-looking parameter changes look better than they are. X055–X057 show that fiddling with `keep_rank`, `swap_lead`, `stop_atr`, and `target_r` produces no meaningful improvement.

So the desk’s real issue is not exit timing on the individual stock; it is over-weighting the sold stock’s post-exit path and under-weighting the replacement edge.

---

**New rules that follow from this**

I am not proposing another `keep_rank` or `stop_atr` change; those have been proposed or tested and show no gain. Two settings remain least explored and fit the analysis:

```json
{"rule": {"trail": 1.0}, "why": "Profit exits leave intra-trade gains on the table (best +6.14 vs exit +4.20) and sold-at-profit stocks drift +0.54% over 20 sessions after exit (t=2.7). A 1-unit risk trail captures part of that drift automatically when price pulls back from the best close, without the open-ended hold of max_hold or the rank-noise delay that confirm=2 would add."}
```

```json
{"rule": {"unranked": 2}, "why": "Rank-faded exits show flat post-exit drift (-0.02 to +0.31 over 20 days, mostly t<1), so a single missing rank is not a crash signal. Waiting one extra evening before closing an unranked stock avoids turnover from data noise without sacrificing the replacement edge, which is the real source of post-exit profit."}
```

No change to `stop_atr`, `keep_rank`, or `confirm` is justified by the backtests shown.