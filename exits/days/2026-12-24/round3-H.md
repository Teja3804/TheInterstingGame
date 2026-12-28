Member J’s conclusion is the weakest.

They claim stop‑reached trades keep falling after exit and that the replacement underperforms, so they propose widening the stop (`stop_atr = 4.5`) and adding `loser_slack = 0.2` because sold‑at‑loss trades “tend to recover.”

The numbers contradict both parts:

- **Stop‑reached drift is positive immediately after exit:** +0.24% the next session, +0.19% at 3 days, +0.08% at 5 days. The stock rises right after we leave. It only turns negative after 10 days (−0.25, t = −0.6) and −0.33% at 20 days (t = −0.5), which is noise, not a persistent drop.
- **Replacement does not persistently underperform after stops:** −0.30% at 5 days (t = −0.8), then +0.04% at 10 days and −0.07% at 20 days. No meaningful, persistent shortfall.
- **Sold‑at‑loss recovery is weak:** +0.10% next day and +0.18% at 20 days (t = 0.7). The direct test of their fix, X014 (`loser_slack = 0.2`), is **−0.35%/month vs the current rule, t = −2.6**. It is clearly worse, not better.

So Member J has the direction backwards: stopped stocks do not keep falling right after exit, giving losers more slack hurts performance, and widening the stop is not supported either (`stop_atr = 4`, `4.5`, `5` are all roughly flat or slightly negative vs current, t ≈ −0.2 to −0.4).

What these results teach about WHY exits go wrong:

1. **Exits are generally early, not late.** Post‑exit drift is positive in nearly every bucket, and stronger since 2024 (+0.24, +0.28, +0.27, +0.25, +0.46, +0.71). We are leaving some trend on the table, but not because we hold losers too long or cut winners too early in a systematic way.
2. **The replacement captures most of that drift.** Every swap is +0.28% at 5 days, +0.35% at 10 days, +0.32% at 20 days. After rank‑faded exits the replacement is +0.44% at 20 days (t = 3.5). Exiting on rank fade is working as intended.
3. **Stop tightness is not the lever.** Stop exits are only 616 of 7,613 trades (~8%). They exit at −9.15% by definition, but the stock does not keep falling immediately after. Widening the stop from 3 to 4, 4.5, or 5 ATR (X010, X012, X015) produces no meaningful gain (all roughly flat or slightly negative, t ≈ −0.2 to −0.4). The cost is the stop event itself, not the distance.
4. **Giving slack fails across the board.** `winner_slack` (X011: −0.36, t = −2.0), `loser_slack` (X014: −0.35, t = −2.6), `confirm` (X013: −0.48, t = −2.2), `trail` (X016/X017: flat), `max_hold` (X018: −0.25, t = −1.8), and `swap_lead` (X019: −0.29, t = −2.1) all underperform or are flat. The current exit rule is already well calibrated; further tuning looks like data mining.

Given that 71 rules have been tried and every exit tweak shown today is flat or worse, **nothing is left to gain from exit parameter tuning**. I propose no new rule changes; the current settings should stand.