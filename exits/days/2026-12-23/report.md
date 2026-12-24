# Exit debate, 2026-12-23 (India)

3 of 10 free models answered, 1 rounds, 18 requests, 5 exit rules tested (54 ever). Every number is a **BACKTEST** of the PAPER account's engine. Nothing is traded.

Current rule: keep_rank=0.65, winner_slack=0, loser_slack=0, winner_from=0, confirm=1, unranked=1, swap_lead=0.2, cooldown=0, trail=0, stop_atr=3, target_r=0, max_hold=20. Worst fall 25.7%, 5728 trades.

## Tested today

- **X005** (B, round 1) `winner_slack=0.3`: +2.31% a month, -0.44 against the current rule, t -2.2; 2012-2015 +3.53 (now +4.50); 2016-2019 +3.05 (now +2.93); 2020-2023 +0.67 (now +1.41); since 2024 +1.80 (now +1.79); worst fall 29% (now 26%); 4018 trades. Gate: rejected (better by more than luck after 54 tries; better in at least three of the four periods). Reason given: Give profitable trades extra slack to stay open longer, capturing more upside before closure.
- **X006** (C, round 1) `winner_from=1, winner_slack=0.2`: +2.70% a month, -0.06 against the current rule, t -0.5; 2012-2015 +4.35 (now +4.50); 2016-2019 +2.90 (now +2.93); 2020-2023 +1.35 (now +1.41); since 2024 +1.85 (now +1.79); worst fall 24% (now 26%); 5597 trades. Gate: rejected (better by more than luck after 54 tries; better in at least three of the four periods). Reason given: Profit exits are followed by a +0.72% drift over 20 days, so winning trades should be allowed to rank worse before closing instead of being sold at the first fade.
- **X007** (C, round 1) `trail=1`: +2.75% a month, -0.01 against the current rule, t -0.1; 2012-2015 +4.52 (now +4.50); 2016-2019 +3.02 (now +2.93); 2020-2023 +1.28 (now +1.41); since 2024 +1.79 (now +1.79); worst fall 26% (now 26%); 5790 trades. Gate: rejected (better by more than luck after 54 tries; better in at least three of the four periods). Reason given: Rank-fade and time-limit exits are followed by strong post-exit drift, so a trailing stop keeps the trade until the price trend gives back one unit of risk instead of closing on a rank or calendar signal.
- **X008** (J, round 1) `keep_rank=0.7, swap_lead=0.3`: +2.71% a month, -0.05 against the current rule, t -0.3; 2012-2015 +4.59 (now +4.50); 2016-2019 +2.93 (now +2.93); 2020-2023 +1.34 (now +1.41); since 2024 +1.48 (now +1.79); worst fall 25% (now 26%); 6134 trades. Gate: rejected (better by more than luck after 54 tries; better in at least three of the four periods; not worse since 2024; not worse in the unseen months). Reason given: Rank faded exits suffer early negative P&L (-0.11/-0.13 at 1-3d) but positive late (+0.24/+0.39 at 10-20d), indicating we sell on temporary dips; raising keep_rank retains positions through noise, and swap_lead=0.3 ensures we only replace fading stocks when a meaningfully better candidate appears, capturing the +0.51/+
- **X009** (J, round 1) `winner_from=1, winner_slack=0.3`: +2.56% a month, -0.20 against the current rule, t -1.4; 2012-2015 +4.20 (now +4.50); 2016-2019 +2.74 (now +2.93); 2020-2023 +1.21 (now +1.41); since 2024 +1.74 (now +1.79); worst fall 26% (now 26%); 5570 trades. Gate: rejected (better by more than luck after 54 tries; better in at least three of the four periods; not worse since 2024; not worse in the unseen months). Reason given: Sold-at-profit exits show early reversal (-0.10/-0.12 at 1-3d) but strong late trend (+0.72 at 20d); winner_slack=0.3 with winner_from=1 allows winners to endure moderate rank decline within profit, capturing more of the trend and reducing premature exits that miss the tail, while the system's +0.47/+0.58/+0.46 swap be

Not tested: B: already tried: confirm=2

## Conclusions

**B**
- timing: we close positions too early, exiting before the trade has enough time to develop.
- wrong: rank faded hurts 4300 trades, showing a -0.11 (‑1.9) result after exit.
- prevent: hold longer or use a time‑limit/trailing rule so the rank stop fading before we exit.

No change passed the gate.

## Judge's verdict

On the whole we do not leave too early. In the BACKTEST the stock we sold gained another 0.16% in the next 10 trading days, but its replacement did about 0.6 points better. Winners we sold do keep going a little (0.72% in 20 days), yet letting them run cost up to 0.44 points a month. The models have tested 9 rules so far and none beat the current one by more than luck, so nothing changes. Model B's advice to hold longer is wrong: its own test earned less.
