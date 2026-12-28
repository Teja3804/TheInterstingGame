**Attack on the weakest conclusion: Member D’s claim that “stop‑ATR is too tight / loser‑slack helps”**

Member D argues that the current `stop_atr=3` is too tight, causing early stop‑outs that lock in deep losses, and that widening the stop plus adding `loser_slack = 0.2` would fix performance. The backtest data comprehensively refute every part of that narrative:

- **Widening `stop_atr` makes things worse:** X010 (`stop_atr=4`): −0.02%/month, t = −0.2; X012 (`stop_atr=4.5`): −0.04%/month, t = −0.4; X015 (`stop_atr=5`): −0.05%/month, t = −0.4. All are flat or slightly worse than the current `stop_atr = 3`.
- **Stop‑reached trades do not keep falling:** 616 of 7613 exits. Post‑exit drifts are **+0.24% at 1 d**, **+0.19% at 3 d**, **+0.08% at 5 d** (all positive, t‑stats near zero). Only at 10 d (−0.25, t = −0.6) and 20 d (−0.33, t = −0.5) does drift turn marginally negative, indistinguishable from noise.
- **Replacement after stop exits does not underperform persistently:** −0.30% at 5 d (t = −0.8), then +0.04% at 10 d, −0.07% at 20 d — no sustained failure.
- **Sold‑at‑loss recovery is weak and positive:** +0.10% at 1 d, +0.18% at 20 d (t = 0.7). The proposed `loser_slack = 0.2` (X014) *degrades* performance by −0.35%/month (t = −2.6), making the recommended remedy counterproductive.

The conclusion that stop tightness or loser slack is the core problem is the weakest of the round. Data show exits cut off continuing winners more than they lock in deep losses, and every direct loosening test (winner_slack, loser_slack, confirm, swap_lead, keep_rank, max_hold) degrades monthly performance.

**What these results teach about WHY exits go wrong**

The backtest evidence teaches that exits are broadly well‑calibrated and do not go wrong in the way Member D suggests:

- The dominant exit channel is “rank faded” (5 015 / 7 613 ≈ 66 % of all exits). Its post‑exit drift is essentially zero (+0.01, −0.01, +0.01 at 1/3/5 d, t ≈ 0), but the replacement consistently outperforms the sold stock (+0.35% at 5 d, +0.43% at 10 d, +0.44% at 20 d since 2024). The exit is not stranding a winner; the sold stock goes sideways while the replacement moves.
- Stop‑reached exits (616 trades) have positive initial drift that turns to noise; they do not lock in deep losses or cause persistent replacement under‑performance.
- Sold‑at‑loss trades recover weakly (+0.10 at 1 d, +0.18 at 20 d, t = 0.7) — they do not stay loss‑making.
- Widening `stop_atr` or adding positive `loser_slack` both degrade monthly returns (−0.02 to −0.05 and −0.35 respectively). The current `stop_atr=3` and `loser_slack=0` are near‑optimal.
- Loosening `winner_slack`, `confirm`, `swap_lead`, `keep_rank`, or `max_hold` all reduce performance (e.g., confirm=2: −0.48%/month, t −2.2; swap_lead=0.4: −0.29, t −2.1; keep_rank=0.7: −0.15, t −1.0). The current settings are close to a local optimum across 77 tested rules.
- Since 2024, post‑exit drift strengthens slightly but the pattern holds: exits cut off continuing winners only mildly, and the replacement mechanism absorbs the edge. The “problem” is not stop tightness or loser slack; it is the natural edge of the rank‑faded exit, which works via replacements.

Given the multiple‑testing context (79 rules have been tried) and the project’s rule 2 caution (“the best of them looks better than it is. Prefer a change with a reason over a lucky number”), no new rule change is statistically justified. The data show that the current parameters are near‑optimal, and every tested tweak moves performance downward or adds noise. There is nothing left to gain from rule changes in the explored dimensions.

**Proposed new rules:** *None.* The results say that nothing is left to gain; the current rule set is robust, and all direct variations tested degrade performance or are statistically indistinguishable from luck. Any apparent improvements (e.g., X025 `unranked=2` or X027 `swap_lead=0.1`) are within the noise of 77+ tested rules and do not provide a reliable edge.