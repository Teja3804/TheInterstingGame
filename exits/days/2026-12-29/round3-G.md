Member F’s weakest conclusion is that exits are closed too early and that a longer maximum hold (with a profit target) captures the post‑exit rebound. The numbers say the opposite.

- The exact combination F proposes was already tested: **X048** (`max_hold=21, target_r=1.5`) lost **‑0.11%/month vs the current rule (t ‑1.1)**. **X051** (`max_hold=21, unranked=3`) lost **‑0.13%/month (t ‑1.3)**. **X049** (`max_hold=21, stop_atr=3.5`) was flat at **+0.01 (t +0.1)**. Three of the four longer‑hold tests are worse; none is meaningfully better.
- F says stop‑losses are hit before the stock can recover. The stop‑reached bucket shows the reverse: those 616 trades peaked at only **+1.62%**, closed at **‑9.16%** (the worst point), and kept falling **‑0.47% at 20d**. They were not stopped too early; they were stopped at the bottom on names that never work. Widening the stop (`stop_atr=3.5`) was tested and was flat, so stop distance is not the lever.
- F says rank‑ and time‑based rules “lock in losses.” The data show they lock in profits: rank‑faded exits average **+1.22%** at exit, time‑limit exits **+5.45%**, and loss‑limit/contract‑end exits **+1.39%**. The only bucket that locks in a large loss is stop‑reached, and that is a selection problem, not an exit‑timing problem.
- The post‑exit drift F cites is real but weak and not capturable by a blanket longer hold. Time‑limit: **+0.86% at 20d (t 1.2, 168 trades)**. Loss‑limit/contract‑end: **+0.84% at 20d (t 2.5)**, but those trades include contract end, which no exit rule can override, and the replacement edge for that bucket is only **+0.19%**.

What the results teach about WHY exits go wrong:

1. **The edge is rotation, not holding.** The only large, statistically clear exit edge is rank‑faded: the replacement beats the sold stock by **+0.41% at 20d (t 3.0)**. Exits that follow rank work; exits that ignore it do not.
2. **Stop‑reached is a selection failure, not an exit‑level failure.** Those trades never work (best +1.62%, exit ‑9.16%, post‑exit ‑0.47%). A wider stop does not fix it (flat test); a tighter stop would just crystallize more small losses on the same broken names.
3. **Non‑rank exits cut trades that keep drifting, but holding everything longer fails.** Left‑ranking (+1.32% at 20d, replacement ‑0.08%) and time‑limit (+0.86% at 20d, replacement ‑0.12%) show the stock drifts after exit while the replacement does not compensate. Yet mechanically extending every trade to 21 sessions loses money, because it forces capital into the stop‑reached and rank‑faded trades too.
4. **The “loss limit” bucket is misnamed.** It exits at an average **+1.39% profit** after a ‑3.52% drawdown. The post‑exit drift is real, but the fix is not a longer maximum hold; that has been tested and failed.

Because the leak is in how we treat losing trades that are fading rank, and because single‑evening rank noise can cause whipsaw, I propose two new, reason‑based rules. Neither is a lucky number; both are the smallest meaningful change in an unexplored setting.

```json
{
  "rule": {
    "loser_slack": -0.2
  },
  "why": "Stop-reached trades peak at +1.62%, close at -9.16%, and keep falling (-0.47% at 20d); widening the stop was tested flat (stop_atr=3.5, +0.01, t +0.1). The fix is not stop distance but exiting losing trades earlier when rank worsens, moving them out of the stop bucket and into rank-faded exits, which average +1.22% at exit with a +0.41% replacement edge at 20d."
}
```

```json
{
  "rule": {
    "confirm": 2
  },
  "why": "Rank-faded is the dominant working exit (replacement +0.41% at 20d, t 3.0), but it triggers on a single evening. Requiring two consecutive evenings out of favour reduces whipsaw from noisy rank ticks and keeps trades that drift up after exit, as seen in left-ranking (+1.32% at 20d) and time-limit (+0.86% at 20d)."
}
```