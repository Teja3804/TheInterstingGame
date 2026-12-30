**Attack on Member F’s weakest conclusion**

F’s weakest claim is that exits go wrong mainly because they are **too early**, especially stop-losses, and that `max_hold=21` plus `target_r=1.5` addresses the root cause. The numbers contradict that.

- The **stop-reached** bucket is not premature stopping: 616 trades peaked at only **+1.62%**, closed at **−9.16%**, and after exit did **+0.23 / +0.09 / +0.02 / −0.38 / −0.41 / −0.47%** at 1/3/5/10/15/20 sessions. The replacement beat the sold stock by **+0.16% at 10d** and **+0.23% at 20d**. These are broken trades, not recoverable ones.
- F’s proposed fixes already fail against the current rule: **X048** (`max_hold=21, target_r=1.5`) is **−0.11%/month, t −1.1**; **X049** (`max_hold=21, stop_atr=3.5`) is **+0.01, t +0.1**; **X047** is **−0.17, t −1.7**; **X051** is **−0.13, t −1.3**; **X050** is **+0.00**. So `max_hold=21` is not a demonstrated gain.
- The **time-limit** bucket is only **168 trades** and shows **+0.86% at 20d, t 1.2**. One extra session of `max_hold` cannot capture a 20-session drift.
- The **loss limit or contract end** bucket exits at an average **+1.39% profit**, not a loss, so calling it “locking in losses” is wrong.

**What the results teach about why exits go wrong**

The core rank rotation is working. The dominant **rank faded** bucket has the replacement beating the sold stock by **+0.36 / +0.43 / +0.41%** at 5/10/20 sessions. The **stop reached** bucket is also working: the stock keeps falling after exit.

The leak is in the smaller **mechanical non-rank exits**:

- **left the ranking**: **+1.32% at 20d**, replacement **−0.08%**
- **loss limit or contract end**: **+0.84% at 20d**, replacement **+0.19%**
- **time limit**: **+0.86% at 20d**, replacement **−0.12%**

But these are only **222 / 1,597 / 168 trades**, and the direct fixes already tested — `unranked=3`, `max_hold=21`, `stop_atr=3.5`, `target_r=1.5`, `swap_lead=0` — are flat or worse. So the evidence does not support delaying rank exits or loosening stops.

**Proposal**

I propose **none**. The remaining least-explored settings — `loser_slack`, `winner_from`, `confirm`, `trail` — mostly change rank or stop behavior that is already working. There is no shown leak there, and `confirm=2` in particular would risk the **+0.41%** replacement edge in the rank-faded bucket. The results say nothing is left to gain from the available exit settings without a new reason.