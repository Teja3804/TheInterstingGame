# Exit debate, 2026-12-30 (India)

6 of 10 free models answered, 4 rounds, 67 requests, 5 exit rules tested (111 ever). Every number is a **BACKTEST** of the PAPER account's engine. Nothing is traded.

Current rule: keep_rank=0.65, winner_slack=0, loser_slack=0, winner_from=0, confirm=1, unranked=1, swap_lead=0.2, cooldown=0, trail=0, stop_atr=3, target_r=0, max_hold=20. Worst fall 26.0%, 7756 trades.

## Tested today

- **X055** (G, round 1) `keep_rank=0.7, swap_lead=0.3`: +1.97% a month, -0.07 against the current rule, t -0.6; 2012-2015 +2.80 (now +2.89); 2016-2019 +2.19 (now +2.59); 2020-2023 +0.69 (now +0.55); since 2024 +2.32 (now +2.14); worst fall 23% (now 26%); 8137 trades. Gate: rejected (better by more than luck after 111 tries; better in at least three of the four periods). Reason given: Rank-faded swaps are the profitable exits; a slightly stricter rank plus a higher swap hurdle should cut marginal swaps without slowing the good ones.
- **X056** (G, round 1) `stop_atr=2.5, target_r=2`: +2.05% a month, +0.02 against the current rule, t +0.2; 2012-2015 +2.61 (now +2.89); 2016-2019 +2.98 (now +2.59); 2020-2023 +0.43 (now +0.55); since 2024 +2.27 (now +2.14); worst fall 25% (now 26%); 7979 trades. Gate: rejected (better by more than luck after 111 tries; better in at least three of the four periods). Reason given: Stop-reached is the only exit group with negative post-exit drift; a tighter stop and a higher target than the failed 0.5/1.5 tests may improve the loss/winner trade-off.
- **X057** (J, round 1) `stop_atr=3.5`: +2.03% a month, -0.00 against the current rule, t -0.0; 2012-2015 +3.08 (now +2.89); 2016-2019 +2.38 (now +2.59); 2020-2023 +0.33 (now +0.55); since 2024 +2.51 (now +2.14); worst fall 29% (now 26%); 7596 trades. Gate: rejected (better by more than luck after 111 tries; better in at least three of the four periods; not worse in the unseen months). Reason given: Wider stop reduces shake-outs at the worst tick; stop-reached exits show immediate +0.28% rebound (t=1.3) and loss-limit exits +0.50% next day (t=5.8), so 3 ATR is too tight.
- **X058** (A, round 3) `max_hold=15`: +1.96% a month, -0.07 against the current rule, t -0.6; 2012-2015 +2.70 (now +2.89); 2016-2019 +2.44 (now +2.59); 2020-2023 +0.51 (now +0.55); since 2024 +2.34 (now +2.14); worst fall 30% (now 26%); 8033 trades. Gate: rejected (better by more than luck after 111 tries; better in at least three of the four periods; not worse in the unseen months; worst fall not clearly bigger). Reason given: Time-limit exits are the only pure 'held too long' group. Their replacement edge is positive at 5 and 10 sessions (+0.31%, +0.49%) but negative at 20 (-0.29%, t=-0.5), and post-exit drift is statistically weak after 10 days (+0.09%, t=0.2). Cutting the hard cap from 20 to 15 rotates stale names into fresh candidates be
- **X059** (B, round 3) `swap_lead=0.15`: +2.03% a month, +0.00 against the current rule; 2012-2015 +2.89 (now +2.89); 2016-2019 +2.59 (now +2.59); 2020-2023 +0.55 (now +0.55); since 2024 +2.14 (now +2.14); worst fall 26% (now 26%); 7756 trades. Gate: rejected (better by more than luck after 111 tries; better in at least three of the four periods). Reason given: Setting a minimum lead for replacement candidates ensures rotation only into stocks that rank meaningfully better (at least 0.15 units), preventing premature exits into marginally better candidates that decay; this follows from the replacement‑edge‑decay pattern where extensions fail because the new candidate's edge er

Not tested: A: already tried: keep_rank=0.7; I: already tried: keep_rank=0.75; I: already tried: confirm=2; J: already tried: keep_rank=0.7; A: already tried: trail=1; A: already tried: unranked=2; B: already tried: stop_atr=3.5; B: already tried: keep_rank=0.7, swap_lead=0.3; G: already tried: unranked=2; I: unknown setting why; I: unknown setting why; J: already tried: stop_atr=4; J: already tried: trail=1; A: already tried: loser_slack=-0.1; B: already tried: confirm=2; G: already tried: unranked=2; I: unknown setting why; I: unknown setting why; J: already tried: confirm=2; J: already tried: unranked=3; A: already tried: unranked=2; A: already tried: winner_from=1, winner_slack=0.1; B: the same as the current rule; B: already tried: swap_lead=0.35; G: already tried: unranked=2; G: already tried: confirm=2; I: unknown setting why; I: unknown setting why; J: already tried: confirm=2; J: already tried: unranked=3

## Conclusions

**A**
- timing: A bit early on average—shares rise +0.39% over 20 days after we exit—but replacements gain +0.34% more, so exits are roughly on time.
- wrong: The sold stock keeps climbing after the most common exit, rank fade (5021 trades): +0.31% over 20 days if held, though the replacement adds +0.40% more.
- prevent: Change nothing: the best of 111 rules improves only +0.02% a month (t +0.2), and stops lock the worst loss at -9.20%.

**G**
- timing: Mostly right: after every exit the stock adds only +0.39% over 20 sessions, while the replacement beats it by +0.34% (t 3.3).
- wrong: Forced exits (loss limit or contract end) are the clearest miss: 1,597 exits, stock rose +0.72% over 20 sessions (t 2.3), while replacement gained only +0.31%.
- prevent: Change nothing. The best of 111 tested rules, X056, adds only +0.02% a month (t 0.2), which is noise; wider stops and time limits did worse.

**I**
- timing: trades are frequently closed too early, especially when the ATR stop is hit before the position can recover.
- wrong: the stop‑loss exit (618 cases) most often causes large losses, with a worst‑case -9.20% after exit.
- prevent: replace the fixed ATR stop with a time‑based exit or tighten the stop distance, since time‑limit exits show positive returns.

**J**
- timing: We exit slightly early overall (post-exit +0.12% at 1d, t=3.3), but replacements beat exited stocks by +0.29% at 5d (t=4.0), so rotation compensates.
- wrong: Stop-losses trigger then reverse: "loss limit" exits show +0.50% next day (t=5.8, 1597 trades), meaning tight stops exit positions that recover.
- prevent: Keep current rule (swap_lead=0.15). No tested variant beats it significantly; wider stops (3.5 ATR) hurt 2016-2023, tighter stops (2.5 ATR) add only +0.02%/month (t=0.2). Rank-fade exits work well.

No change passed the gate.

## Judge's verdict

Timing is about right (BACKTEST): a sold stock rises 0.39% over 20 sessions, but its replacement beats it by 0.34% (t 3.3). The costliest exits are the 618 stops, averaging -9.20% (BACKTEST). Five rules tested; the best, a 2.5 ATR stop with a 2R target, added 0.02% a month (t 0.2), so nothing changes. PAPER has 17 exits, too few to judge. Wrong: J called the current rule swap_lead 0.15 (it is 0.2); I said stops close too early, yet stopped stocks fall 0.37% over the next 20 sessions.
