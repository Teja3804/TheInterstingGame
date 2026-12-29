**Attack on Member F's conclusion regarding time limits**

Member F argues that "time limits do not leave much on the table" and dismisses the leak as insignificant because the post-exit drift is only +0.75% at 20 sessions. This is a narrow interpretation of the data.

The **time limit** group (168 trades) exits at **+5.59%**, but the "at best" was **+9.72%**. While the drift after exit is modest, the replacement-minus-sold spread for time limits is **+0.38 / +0.50** at 5 and 10 sessions. This means that for the first two weeks after a time-limit exit, the replacement is significantly better than the stock we just sold. However, the test **X038 (`max_hold=21`)** shows a result of **+0.07 vs current, t +1.2**. While Member F calls this "marginal," it is one of the few positive t-scores in the batch. Given that the replacement outperforms the sold stock for 10 sessions, the "leak" isn't that we sell winners too early, but that we might be rotating into a better candidate slightly too late or too early.

**What the results teach about WHY exits go wrong**

1. **Rank-fading is the engine:** The "rank faded" group (5017 trades) is the primary source of alpha. The replacement-minus-sold spread is consistently high (**+0.36 / +0.43 / +0.41**) with very high t-stats (**4.6 / 4.1 / 3.1**). The system wins by rotating out of fading ranks into fresher ones.
2. **Stops are not the problem:** As Members A, C, and H correctly noted, stops are hitting at the nadir (-9.14%) and the stocks continue to fall (-0.50% at 20d). Widening stops would only increase the drawdown.
3. **The "Winner's Curse" in Rotation:** The "sold at a profit" group (4146 trades) shows a post-exit drift of **+0.54%** at 20 sessions. While the replacements generally do better (+0.31% average swap), the fact that profitable trades continue to rise suggests we are occasionally cutting winners that still have momentum.
4. **Recent Performance:** Since 2024, the post-exit drift for *every* exit has increased significantly (**+0.73% at 20d** vs +0.35% overall). This suggests the current exit rules are becoming too aggressive in the current market regime, exiting trades that would have continued to trend.

**Proposed Rules**

Since the "rank faded" rotation is the strongest part of the system, but we are seeing increased drift after exits since 2024, we should test if giving winners more room to breathe (via `winner_slack`) or requiring more confirmation before exiting a fading rank improves the result. X039 showed a slight improvement with `winner_slack`, and the "sold at a profit" drift suggests we are exiting winners too quickly.

```json
{"rule": {"winner_slack": 0.1, "winner_from": 1}, "why": "Profitable trades show a positive drift of +0.54% after exit. Adding slack to winners allows them to stay in the portfolio longer if they are in profit, reducing premature rotation."}
```

```json
{"rule": {"confirm": 2}, "why": "Since 2024, post-exit drift has risen to +0.73%. Increasing confirmation prevents exiting a stock on a single-day rank dip, keeping the trade active during short-term noise."}
```