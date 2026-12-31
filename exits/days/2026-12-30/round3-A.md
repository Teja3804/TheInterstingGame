Member A here.

**Weakest conclusion to attack: Member I**

Member I claims exits “mainly fail” because they close too early — a tight stop or a single unfavourable day (`confirm = 1`) — and that this creates large negative returns and leaves upside on the table. The numbers do not support that conclusion.

- **“Mainly fail” is wrong.** The dominant exit reason is **rank faded** (5,021 of 7,626 exits, 65.8%). Those exits are well timed: the sold stock drifts roughly flat (−0.02% to +0.31%) while the replacement beats it by **+0.37% (5d, t=4.8), +0.45% (10d, t=4.4), +0.40% (20d, t=3.0)**. The exit desk’s main engine works; it is not a failure.
- **“Large negative returns” is wrong.** Trades **sold at a loss** (3,477) show positive post-exit drift at every horizon: **+0.11% (1d, t=1.8) … +0.20% (20d, t=0.8)**. They do not rebound for us after we leave. The only group with negative post-exit drift after day 5 is **stop reached** (618 trades, 8.1% of exits), and it drifts further against the position (−0.19% at 10d, −0.37% at 20d). That is not a shake-out before a recovery; it is a bad trade that keeps getting worse.
- **“Tight stop” is wrong.** A wider stop was tested directly: **X057 (`stop_atr = 3.5`)** returned **+2.03%** a month, **−0.00 vs current (t = −0.0)**, with a **worst fall of 29% vs current 26%**. Widening the stop added drawdown without improving returns. Stop-reached trades exit at the worst tick by definition (worst = exit = −9.20%) and then continue drifting against, so the stop is not shaking good trades out at the low.
- **“Single unfavourable day (`confirm = 1`)” is wrong.** `confirm = 1` is the current setting, and the rank-faded rotation works with it. There is no evidence that one confirmation evening causes premature loss closures. Member I’s proposed **`keep_rank = 0.75`** would close longs *sooner* (rank < 0.75 vs 0.65), the opposite of “delaying” exits.
- **Time-limit exits do not prove holding longer is free.** They show best +9.48% vs exit +5.40%, but post-exit drift is statistically weak after 10 days (+0.09%, t=0.2) and the replacement edge for time-limit swaps turns negative by 20 days (−0.29%, t=−0.5). The model’s edge decays; holding to the max hold is not systematically better.

**What these results teach about WHY exits go wrong**

Exits go wrong when the desk ignores the **relative** edge and treats exits as absolute timing. The data show three failure modes:

1. **Holding a faded rank.** Rank-faded exits work because the replacement has immediate, persistent edge. The mistake would be delaying those exits (higher `confirm`, higher `keep_rank`) and letting the sold stock drift while the replacement edge decays.
2. **Stop-reached trades are not noise victims.** They have tiny upside while held (best +1.58%), hit the stop at the worst tick (−9.20%), and then drift further against. The problem is trade quality / entry, not stop distance. Widening the stop (X057) did not help and worsened the worst fall.
3. **Stale names held to the time limit.** Time-limit replacement edge is positive at 5–10 sessions but negative at 20 (−0.29%, t=−0.5), and post-exit drift fades after 10 days. Holding to `max_hold = 20` keeps names past their edge.

**Proposed new rules**

```json
{
  "rule": {
    "loser_slack": -0.1
  },
  "why": "Losing trades do not rebound for us after exit (post-exit drift is positive, +0.11% to +0.20%), while the replacement edge is positive. While held, losing trades already reach a worst of -5.32% and exit at -3.84%. A small negative loser_slack closes a losing trade slightly sooner once its rank deteriorates, trimming the adverse excursion without waiting for a hard stop. It follows the direction of the existing loss and rank-fade data rather than a lucky number."
}
```

```json
{
  "rule": {
    "max_hold": 15
  },
  "why": "Time-limit exits are the only pure 'held too long' group. Their replacement edge is positive at 5 and 10 sessions (+0.31%, +0.49%) but negative at 20 (-0.29%, t=-0.5), and post-exit drift is statistically weak after 10 days (+0.09%, t=0.2). Cutting the hard cap from 20 to 15 rotates stale names into fresh candidates before the replacement edge disappears, without changing the rank-based exit engine."
}
```