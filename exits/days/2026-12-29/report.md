# Exit debate, 2026-12-29 (India)

5 of 10 free models answered, 6 rounds, 88 requests, 8 exit rules tested (106 ever). Every number is a **BACKTEST** of the PAPER account's engine. Nothing is traded.

Current rule: keep_rank=0.65, winner_slack=0, loser_slack=0, winner_from=0, confirm=1, unranked=1, swap_lead=0.2, cooldown=0, trail=0, stop_atr=3, target_r=0, max_hold=20. Worst fall 27.5%, 7772 trades.

## Tested today

- **X047** (D, round 1) `cooldown=5, max_hold=21`: +1.99% a month, -0.17 against the current rule, t -1.7; 2012-2015 +2.49 (now +2.43); 2016-2019 +2.24 (now +2.66); 2020-2023 +0.97 (now +1.29); since 2024 +2.41 (now +2.32); worst fall 27% (now 28%); 7664 trades. Gate: rejected (better by more than luck after 106 tries; better in at least three of the four periods; not worse in the unseen months). Reason given: Contract-end/time-limit exits rebound more than the replacement (+0.84/+0.86% vs +0.19/-0.12% at 20d), so a one-session longer hold plus cooldown may reduce premature non-rank exits without slowing rank-faded exits.
- **X048** (H, round 1) `max_hold=21, target_r=1.5`: +2.05% a month, -0.11 against the current rule, t -1.1; 2012-2015 +2.53 (now +2.43); 2016-2019 +2.41 (now +2.66); 2020-2023 +1.14 (now +1.29); since 2024 +2.17 (now +2.32); worst fall 28% (now 28%); 7858 trades. Gate: rejected (better by more than luck after 106 tries; better in at least three of the four periods; not worse since 2024; not worse in the unseen months). Reason given: Extends the maximum hold by one session to capture the persistent post-exit drift, while taking profits at 1.5× risk to prevent giving back gains on extended moves; both changes showed independent +0.07%/month improvements.
- **X049** (H, round 1) `max_hold=21, stop_atr=3.5`: +2.17% a month, +0.01 against the current rule, t +0.1; 2012-2015 +2.67 (now +2.43); 2016-2019 +2.39 (now +2.66); 2020-2023 +1.23 (now +1.29); since 2024 +2.54 (now +2.32); worst fall 27% (now 28%); 7608 trades. Gate: rejected (better by more than luck after 106 tries; better in at least three of the four periods). Reason given: Pairs the longer hold with a modestly wider initial stop to reduce the premature 'loss limit' exits that show strong mean-reversion after exit, without the drawdown penalty seen at stop_atr=4.
- **X050** (D, round 2) `swap_lead=0`: +2.16% a month, +0.00 against the current rule; 2012-2015 +2.43 (now +2.43); 2016-2019 +2.66 (now +2.66); 2020-2023 +1.29 (now +1.29); since 2024 +2.32 (now +2.32); worst fall 28% (now 28%); 7772 trades. Gate: rejected (better by more than luck after 106 tries; better in at least three of the four periods). Reason given: Rank-faded swaps are the one bucket where the replacement clearly wins (+0.36/+0.43/+0.41% at 5/10/20d); removing the 0.2 lead requirement lets the model rotate sooner instead of holding fading names.
- **X051** (H, round 2) `max_hold=21, unranked=3`: +2.03% a month, -0.13 against the current rule, t -1.3; 2012-2015 +2.56 (now +2.43); 2016-2019 +2.37 (now +2.66); 2020-2023 +1.15 (now +1.29); since 2024 +2.07 (now +2.32); worst fall 27% (now 28%); 7587 trades. Gate: rejected (better by more than luck after 106 tries; better in at least three of the four periods; not worse since 2024). Reason given: Combines the one-session time-limit extension (addressing the +0.86% post-exit drift on time-limit exits) with a 3-session unranked grace period (addressing the +1.32% rebound on unranked exits). Since 2024 the post-exit drift widened to +0.75% at 20d (t=3.3) across all types, confirming the regime demands simultaneous
- **X052** (G, round 3) `loser_slack=-0.2`: +1.99% a month, -0.17 against the current rule, t -1.3; 2012-2015 +2.52 (now +2.43); 2016-2019 +2.44 (now +2.66); 2020-2023 +0.79 (now +1.29); since 2024 +2.34 (now +2.32); worst fall 26% (now 28%); 8814 trades. Gate: rejected (better by more than luck after 106 tries; better in at least three of the four periods). Reason given: Stop-reached trades peak at +1.62%, close at -9.16%, and keep falling (-0.47% at 20d); widening the stop was tested flat (stop_atr=3.5, +0.01, t +0.1). The fix is not stop distance but exiting losing trades earlier when rank worsens, moving them out of the stop bucket and into rank-faded exits, which average +1.22% at 
- **X053** (D, round 4) `winner_from=1, winner_slack=-0.1`: +2.09% a month, -0.07 against the current rule, t -1.0; 2012-2015 +2.42 (now +2.43); 2016-2019 +2.52 (now +2.66); 2020-2023 +1.14 (now +1.29); since 2024 +2.40 (now +2.32); worst fall 27% (now 28%); 7772 trades. Gate: rejected (better by more than luck after 106 tries; better in at least three of the four periods). Reason given: Winner exits show +0.54% post-exit drift at 20d, but the table does not show a bucket-specific replacement differential; a small negative winner slack after 1R tests whether fading winners should give back less, without a blanket longer hold.
- **X054** (H, round 5) `trail=0.5`: +1.81% a month, -0.35 against the current rule, t -2.6; 2012-2015 +2.44 (now +2.43); 2016-2019 +2.08 (now +2.66); 2020-2023 +0.78 (now +1.29); since 2024 +2.02 (now +2.32); worst fall 27% (now 28%); 8557 trades. Gate: rejected (better by more than luck after 106 tries; better in at least three of the four periods; not worse since 2024). Reason given: Winners give back ~4% from peak before Contract End/Time Limit (Max Fav - Exit). A trail of 0.5 Risk (~1.5 ATR) converts those forced exits into voluntary trail exits at higher prices. Voluntary exits (Rank Faded, Sold at Profit) show neutral replacement edge; trail exits should behave similarly while capturing the giv

Not tested: D: already tried: cooldown=5; F: unknown setting why; F: unknown setting why; G: already tried: stop_atr=2.5; G: already tried: keep_rank=0.7; D: already tried: unranked=2; F: already tried: max_hold=21; F: already tried: target_r=1.5; G: already tried: cooldown=5; G: already tried: unranked=2; H: already tried: unranked=3; I: already tried: max_hold=21; I: already tried: target_r=1.5; F: unknown setting drift_threshold; F: unknown setting cooldown_after_loss; G: already tried: confirm=2; H: already tried: confirm=2; H: already tried: winner_from=1, winner_slack=0.2; D: already tried: trail=1; F: unknown setting why; F: unknown setting why; G: already tried: confirm=2; G: already tried: trail=1; H: already tried: trail=1.5; H: already tried: confirm=3; I: already tried: swap_lead=0.3; I: already tried: trail=1.5; D: already tried: trail=1; D: already tried: cooldown=5; F: unknown setting post_exit_hold; F: unknown setting rank_fade_buffer; H: already tried: keep_rank=0.7; D: already tried: unranked=2; D: already tried: confirm=2; F: already tried: target_r=1; F: already tried: trail=0.5; I: already tried: confirm=3; I: already tried: unranked=3

## Conclusions

**D**
- timing: Broadly right: replacements beat sold stocks by +0.36 at 10 sessions. But loss-limit/contract-end and time-limit exits are too early: sold stocks gained +0.84 and +0.86 at 20 sessions.
- wrong: The common rank-faded exit is not the problem: 5,018 exits, replacement ahead +0.43 at 10 days. The real leak is loss-limit/contract-end: 1,597 exits, sold stock +0.84 at 20 days versus replacement +0.19.
- prevent: Do not change: the best rule, X049, adds only +0.01% a month with t +0.1 after 106 tests, which is noise. The current exit rules are broadly working.

**F**
- timing: we exit too early, capturing only about 0.5% of the potential upside while the best would have been around 4%.
- wrong: stop‑reached exits occur in 616 trades and produce –0.9% to –0.8% losses (t –0.9 to –0.8).
- prevent: widen the stop distance or replace it with a time‑based exit to avoid frequent early stop losses.

**G**
- timing: We leave a bit early—stocks rise +0.13% to +0.39% after exit—but replacements outperform by +0.29% to +0.36%, so exits are not costly.
- wrong: The most common costly exit is selling at a loss (3474 trades); the stock then drifts up +0.10% the next day and +0.21% after 20 days, so we often book losses just before a bounce.
- prevent: Nothing should change. The best of 106 tested rules adds only +0.01% a month (t +0.1), and replacements gain +0.29% to +0.36% more than the sold stock after a swap, so rotating out already works.

**H**
- timing: We exit too early overall; stocks rise +0.39% (t=2.4) over 20 sessions post-exit, with winners continuing +0.54% (t=2.8) and forced exits on losers seeing +0.84% (t=2.5) reversals.
- wrong: Most frequent exit "rank faded" (5018 trades) leaves +0.30% (t=2.1) on table at 20 days, but replacement beats it by +0.41% (t=3.0); profitable exits (4147) forgo +0.54% (t=2.8).
- prevent: No tested rule beats current meaningfully (best +0.01%, t=0.1); rotation works—replacements outperform exited stocks +0.29% at 5d (t=3.7)—so keep rule; early exits on winners are cost of systematic rotation.

No change passed the gate.

## Judge's verdict

_Awaiting the judge._
