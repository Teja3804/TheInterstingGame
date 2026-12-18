# Strategy lab, 2026-12-18 (India)

Research only. **BACKTEST** = development period up to 2025-12-09; validation up to 2026-06-15; the final test period from 2026-06-16 is never shown to the models. **PAPER** = simulated forward from the date an idea was frozen. Today's list of large companies flatters past results (survivorship bias). Nothing here is advice or a trade.

Latest candle: 2026-12-18 · Nifty 50 regime: Bullish · ideas tried in total: 32 · members: A, B, C, D

## Desk review of the paper account

**Judge's message:** Nothing passed the gate today: 9 ideas, 32 tried in total, best lower bound -0.139R (BACKTEST). Every idea lost money on validation (-0.233R to -0.51R, BACKTEST). Two were near-repeats of earlier ideas, which only raise the bar. PAPER: one holding, LT.NS 116 shares, +Rs 3,041 (+0.61%); account Rs 50,03,041, 89.97% cash. The desk replay is flat (+0.0% in 3 of 4 years, BACKTEST) because nothing is approved and fill-ins stay blocked while the scoring model loses; the members' 'deploy more cash' changes break your 5-position minimum and none won more than 1 of 4 years. Nothing applied or recommended. Idle cash is deliberate, not a fault.

Rule change applied to the paper account: none.

Computed by the code (BACKTEST replays of the paper rules, one-year windows, newest first):

- Current paper rules, replayed (BACKTEST), newest year first: 2025-12→2026-12 +0.0% (Nifty -1.1%), 2024-12→2025-12 +0.0% (Nifty +6.1%), 2023-12→2024-12 +3.9% (Nifty +17.7%), 2022-12→2023-12 +0.0% (Nifty +10.9%).
- No tested change beat the current rules in most years.
- Biggest average gain: target at 3R (+2.3% a year vs +1.0%), but it beat the current rules in only 1 of 4 years.

| Id | Change | 2025-12→2026-12 | 2024-12→2025-12 | 2023-12→2024-12 | 2022-12→2023-12 | Won | Avg | Avg worst fall | Your rules |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|
| V0 | current settings | +0.0% | +0.0% | +3.9% | +0.0% | 0/4 | +1.0% | 3.1% | inside |
| V1 | fill-ins only at the minimum score | +0.0% | +0.0% | +2.1% | +0.0% | 0/4 | +0.5% | 2.9% | breaks: fill-ins only at the minimum score: cash and holdings rules can be missed |
| V2 | no fill-ins | +0.0% | +0.0% | -0.2% | +0.0% | 0/4 | -0.1% | 2.4% | breaks: no fill-ins: cash can stay above your max_cash_pct and holdings below your minimum |
| V3 | stop at 3x ATR | +0.0% | +0.0% | +2.0% | -0.4% | 0/4 | +0.4% | 3.0% | inside |
| V4 | target at 3R | +0.0% | +0.0% | +10.1% | -0.8% | 1/4 | +2.3% | 2.8% | inside |
| V5 | hold at most 10 sessions | +0.0% | +0.0% | -2.5% | -0.2% | 0/4 | -0.7% | 3.5% | inside |
| V6 | defensive at 4% drawdown | +0.0% | +0.0% | +3.9% | +0.0% | 0/4 | +1.0% | 3.1% | inside |
| K1 | member A: addresses concentration risk from top-3 stock dominance and paper account cash hoarding by allowing up to 3 positions while guaranteeing at least one active trade | +0.0% | +0.0% | +0.1% | -1.1% | 0/4 | -0.2% | 2.1% | breaks: min_positions 1 is below your 5 |
| K2 | member C: Force capital deployment and minimum diversification; current 90% cash and 1 position guarantee underperformance in bull markets | +0.0% | +0.0% | +3.9% | +0.0% | 0/4 | +1.0% | 3.1% | breaks: min_positions 2 is below your 5 |

Nifty 50 per window: -1.1%, 6.1%, 17.7%, 10.9%. A change the judge may apply by itself must stay inside your rules, win most windows and not deepen the average worst fall; anything else needs your OK.

Members' desk notes (OPINION):

- **A:** Current paper rules remain optimal across 4 annual windows: +0.0%, +0.0%, +3.9%, +0.0% vs Nifty +1.1%, +6.1%, +17.7%, +10.9%. No tested variant consistently outperformed; the best (target 3R, V4) beat current only once. Robustness favors maintaining existing rules.
- **C:** The paper account holds 90% cash with a single position despite a bullish Nifty regime, producing 0% returns in three of four backtested years while the 4-slot development backtest delivers 11.73%. This capital non-deployment is the single largest drag; no rule variant tested improves consistency, but the current cash-hoarding behavior guarantees underperformance in rising markets.
- **D:** The paper account is stagnant, returning 0.0% in three of the last four years. The current strategy is failing to capture momentum or mean reversion effectively, as evidenced by the backtest where most breakout and momentum-rank ideas yielded negative expectancy. The only variant showing any significant upside was V4 (target 3R), which yielded +10.1% in 2023 but failed in others. We are currently under-invested or missing entries. We need to increase the aggressiveness of our capital deployment to overcome the drag of costs and slippage, as the current 89.97% cash position provides no growth.

## Current scoring model (BACKTEST, development period)

409 trades · expectancy 0.063R · profit factor 1.118 · win rate 0.435 · by year {'2022': -0.145, '2023': 0.304, '2024': -0.001, '2025': -0.077}

## Today's ideas (BACKTEST, development period)

| Id | By | Idea | Trades | Expectancy | vs current | PF | Top-3 share | Validation | vs current (validation) | Votes |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| T0024 | A | `sector_rotation(exit_share=0.5,lookback=63,top_share=0.3)|regime=not_bearish|min_score=-|exec=max_holding_sessions=15,stop_atr_multiple=2.5,target_r_multiple=2` | 387 | -0.01R | -0.073R | 0.974 | 0.693 | -0.469R (40) | 0.098R | 0 |
| T0025 | A | `turn_of_month(days_before=3)|regime=bullish_only|min_score=-|exec=max_holding_sessions=5,stop_atr_multiple=2,target_r_multiple=2` | 560 | -0.021R | -0.084R | 0.935 | 0.574 | -0.233R (60) | 0.334R | 0 |
| T0026 | A | `nr_breakout(n=5,trend_window=50)|regime=not_bearish|min_score=-|exec=max_holding_sessions=21,stop_atr_multiple=2,target_r_multiple=2` | 371 | 0.074R | 0.011R | 1.145 | 0.474 | -0.456R (31) | 0.111R | 0 |
| T0027 | C | `sector_rotation(exit_share=0.5,lookback=63,top_share=0.3)|regime=bullish_only|min_score=-|exec=max_holding_sessions=15,stop_atr_multiple=2.5,target_r_multiple=2` | 359 | -0.019R | -0.082R | 0.951 | 0.693 | -0.403R (34) | 0.164R | 0 |
| T0028 | C | `bollinger_reversion(num_std=2,window=20)|regime=bullish_only|min_score=50|exec=max_holding_sessions=10,stop_atr_multiple=2,target_r_multiple=2` | 12 | 0.078R | 0.015R | 1.229 | 0.785 | -0.465R (1) | 0.102R | 0 |
| T0029 | C | `near_high(exit_window=20,within_pct=3)|regime=not_bearish|min_score=55|exec=max_holding_sessions=15,stop_atr_multiple=2,target_r_multiple=2.5` | 424 | -0.069R | -0.132R | 0.853 | 0.55 | -0.309R (41) | 0.258R | 0 |
| T0030 | D | `volume_breakout(enter=20,leave=10,volume_multiple=1.8)|regime=bullish_only|min_score=50|exec=max_holding_sessions=15,stop_atr_multiple=2,target_r_multiple=2.5` | 173 | -0.078R | -0.141R | 0.86 | 0.629 | -0.51R (11) | 0.057R | 0 |
| T0031 | D | `rsi_reversion(enter_below=25,exit_above=55,period=5)|regime=bullish_only|min_score=-|exec=max_holding_sessions=10,stop_atr_multiple=2,target_r_multiple=2` | 263 | -0.011R | -0.074R | 0.965 | 0.691 | -0.37R (24) | 0.197R | 0 |
| T0032 | D | `sma_trend(window=30)|regime=bullish_only|min_score=70|exec=max_holding_sessions=21,stop_atr_multiple=2,target_r_multiple=2` | 43 | -0.163R | -0.226R | 0.676 | 0.61 | -0.43R (3) | 0.137R | 0 |

- **T0024**: sector_rotation (exit_share = 0.5, lookback = 63, top_share = 0.3): Enter when the stock's sector is in the strongest `top_share` of sectors by average `lookback`-session return (over the 20 stocks) and the stock's own return is positive; exit when the sector drops out of the strongest `exit_share` (at least `top_share`). Entry filter: only when the Nifty 50 regime is not bearish. Own exits: max_holding_sessions = 15, stop_atr_multiple = 2.5, target_r_multiple = 2. Hypothesis: Indian large-cap stocks exhibit strong sector-level momentum (e.g., banking rallies, IT cycles), so rotating into the strongest sector by 63-session return captures cross-stock trends with built-in diversification, reducing single-stock idiosyncratic risk.
- **T0025**: turn_of_month (days_before = 3): Turn of the month. Enter on the first session within `days_before` calendar days of the month's end; exit from the 5th calendar day of the next month. Entry filter: only when the Nifty 50 regime is bullish only. Own exits: max_holding_sessions = 5, stop_atr_multiple = 2, target_r_multiple = 2. Hypothesis: Indian stocks often experience month-end buying pressure from index rebalancing and institutional flows, and entering on the first session within 3 days of month-end while the Nifty regime is bullish can capture short-term continuation with defined, limited holding periods.
- **T0026**: nr_breakout (n = 5, trend_window = 50): Narrow-range breakout. Yesterday's range (high - low) was the narrowest of the last `n` sessions and today's close is above yesterday's high, with the close above its `trend_window`-session average; exit when the close falls below that average. Entry filter: only when the Nifty 50 regime is not bearish. Own exits: max_holding_sessions = 21, stop_atr_multiple = 2, target_r_multiple = 2. Hypothesis: After consecutive narrow-range sessions, breakouts in Indian large-caps tend to initiate sustained moves as volatility expansion following consolidation is common, and capturing the close above yesterday's high with a trend filter filters false starts.
- **T0027**: sector_rotation (exit_share = 0.5, lookback = 63, top_share = 0.3): Enter when the stock's sector is in the strongest `top_share` of sectors by average `lookback`-session return (over the 20 stocks) and the stock's own return is positive; exit when the sector drops out of the strongest `exit_share` (at least `top_share`). Entry filter: only when the Nifty 50 regime is bullish only. Own exits: max_holding_sessions = 15, stop_atr_multiple = 2.5, target_r_multiple = 2. Hypothesis: Nifty 50 constituents span banking, IT, consumer, energy, auto, pharma, cement; in bull regimes sector leadership rotates and this captures the strongest sector's momentum while the regime filter avoids bear-market whipsaws
- **T0028**: bollinger_reversion (num_std = 2, window = 20): Mean reversion in an uptrend. Enter when the close is below the lower Bollinger band (`window` sessions, `num_std` deviations) and above its 200-session average; exit at or above the middle band. Entry filter: only when the Nifty 50 regime is bullish only; only when the opportunity score is at least 50. Own exits: max_holding_sessions = 10, stop_atr_multiple = 2, target_r_multiple = 2. Hypothesis: Large-cap Indian stocks in uptrends (close > SMA200) frequently revert to the mean after overshoot; entering at lower band and exiting at middle band exploits this with tight risk control, unlike the failed volatility_squeeze which required a squeeze precondition
- **T0029**: near_high (exit_window = 20, within_pct = 3): Enter when the close is within `within_pct`% of the previous 250-session high and above its 50-session average; exit when the close falls below its `exit_window`-session average. Entry filter: only when the Nifty 50 regime is not bearish; only when the opportunity score is at least 55. Own exits: max_holding_sessions = 15, stop_atr_multiple = 2, target_r_multiple = 2.5. Hypothesis: Stocks within 3% of 250-session highs and above 50-session average show persistent momentum in Indian large caps; the 20-session exit trail captures trend continuation while the regime filter avoids breakdowns
- **T0030**: volume_breakout (enter = 20, leave = 10, volume_multiple = 1.8): Enter on a close above the previous `enter`-session high on volume at least `volume_multiple` times the previous 20 sessions' average; exit on a close below the previous `leave`-session low. Entry filter: only when the Nifty 50 regime is bullish only; only when the opportunity score is at least 50. Own exits: max_holding_sessions = 15, stop_atr_multiple = 2, target_r_multiple = 2.5. Hypothesis: High-volume breakouts in Nifty 50 constituents often signal institutional accumulation.
- **T0031**: rsi_reversion (enter_below = 25, exit_above = 55, period = 5): Enter when the `period`-session RSI is below `enter_below` and the close is above its 200-session average; exit when the RSI is above `exit_above`. Entry filter: only when the Nifty 50 regime is bullish only. Own exits: max_holding_sessions = 10, stop_atr_multiple = 2, target_r_multiple = 2. Hypothesis: Strong stocks in bullish sectors often experience short-lived RSI oversold conditions during healthy corrections.
- **T0032**: sma_trend (window = 30): Enter when the close crosses above its N-session SMA; exit when the close is below it. Entry filter: only when the Nifty 50 regime is bullish only; only when the opportunity score is at least 70. Own exits: max_holding_sessions = 21, stop_atr_multiple = 2, target_r_multiple = 2. Hypothesis: Combining price-based trend signals with high opportunity scores reduces the frequency of false trend entries.

Rejected proposals: D: rule change: min_positions cannot exceed max_positions

## Risk desk approval gate

Ideas tried so far: 32. Edge bar: development + validation average R minus 2.96 standard errors must be above zero (the multiplier rises with every idea tried). Final-test results below were never shown to the models.

- **T0024** `sector_rotation(exit_share=0.5,lookback=63,top_share=0.3)|regime=not_bearish|min_score=-|exec=max_holding_sessions=15,stop_atr_multiple=2.5,target_r_multiple=2`: **screened out** (430 trades, average -0.0543R, lower bound -0.1862R). Failed: edge bar for 32 ideas tried: mean R - 2.96 x standard error above 0 (lower bound -0.186R); beats the current model on development by at least 0R (-0.073); best three stocks under 50% of profit (0.853); at least 50% of years positive (20%).
- **T0025** `turn_of_month(days_before=3)|regime=bullish_only|min_score=-|exec=max_holding_sessions=5,stop_atr_multiple=2,target_r_multiple=2`: **screened out** (620 trades, average -0.0412R, lower bound -0.1403R). Failed: edge bar for 32 ideas tried: mean R - 2.96 x standard error above 0 (lower bound -0.140R); beats the current model on development by at least 0R (-0.084); best three stocks under 50% of profit (0.648); at least 50% of years positive (40%).
- **T0026** `nr_breakout(n=5,trend_window=50)|regime=not_bearish|min_score=-|exec=max_holding_sessions=21,stop_atr_multiple=2,target_r_multiple=2`: **screened out** (406 trades, average 0.0406R, lower bound -0.139R). Failed: edge bar for 32 ideas tried: mean R - 2.96 x standard error above 0 (lower bound -0.139R); at least 50% of years positive (40%).
- **T0027** `sector_rotation(exit_share=0.5,lookback=63,top_share=0.3)|regime=bullish_only|min_score=-|exec=max_holding_sessions=15,stop_atr_multiple=2.5,target_r_multiple=2`: **screened out** (396 trades, average -0.0538R, lower bound -0.1925R). Failed: edge bar for 32 ideas tried: mean R - 2.96 x standard error above 0 (lower bound -0.192R); beats the current model on development by at least 0R (-0.082); best three stocks under 50% of profit (0.781); at least 50% of years positive (20%).
- **T0028** `bollinger_reversion(num_std=2,window=20)|regime=bullish_only|min_score=50|exec=max_holding_sessions=10,stop_atr_multiple=2,target_r_multiple=2`: **screened out** (13 trades, average 0.0361R, lower bound -0.673R). Failed: at least 100 closed trades (has 13); edge bar for 32 ideas tried: mean R - 2.96 x standard error above 0 (lower bound -0.673R); best three stocks under 50% of profit (0.76); at least 50% of years positive (40%).
- **T0029** `near_high(exit_window=20,within_pct=3)|regime=not_bearish|min_score=55|exec=max_holding_sessions=15,stop_atr_multiple=2,target_r_multiple=2.5`: **screened out** (468 trades, average -0.0916R, lower bound -0.2358R). Failed: edge bar for 32 ideas tried: mean R - 2.96 x standard error above 0 (lower bound -0.236R); beats the current model on development by at least 0R (-0.132); best three stocks under 50% of profit (0.697); at least 50% of years positive (20%).
- **T0030** `volume_breakout(enter=20,leave=10,volume_multiple=1.8)|regime=bullish_only|min_score=50|exec=max_holding_sessions=15,stop_atr_multiple=2,target_r_multiple=2.5`: **screened out** (185 trades, average -0.1026R, lower bound -0.3627R). Failed: edge bar for 32 ideas tried: mean R - 2.96 x standard error above 0 (lower bound -0.363R); beats the current model on development by at least 0R (-0.141); best three stocks under 50% of profit (0.708); at least 50% of years positive (20%).
- **T0031** `rsi_reversion(enter_below=25,exit_above=55,period=5)|regime=bullish_only|min_score=-|exec=max_holding_sessions=10,stop_atr_multiple=2,target_r_multiple=2`: **screened out** (288 trades, average -0.04R, lower bound -0.1729R). Failed: edge bar for 32 ideas tried: mean R - 2.96 x standard error above 0 (lower bound -0.173R); beats the current model on development by at least 0R (-0.074); best three stocks under 50% of profit (0.742); at least 50% of years positive (20%).
- **T0032** `sma_trend(window=30)|regime=bullish_only|min_score=70|exec=max_holding_sessions=21,stop_atr_multiple=2,target_r_multiple=2`: **screened out** (46 trades, average -0.1803R, lower bound -0.6155R). Failed: at least 100 closed trades (has 46); edge bar for 32 ideas tried: mean R - 2.96 x standard error above 0 (lower bound -0.615R); beats the current model on development by at least 0R (-0.226); best three stocks under 50% of profit (0.683); at least 50% of years positive (40%).

## Paper-tracked ideas (PAPER, forward from the freeze date)

None yet.

2 busy seat(s) were tried with a backup model (names in seats.json).

Free OpenRouter requests: the lab used 18 today; 45 of the day's allowance left afterwards.

## Judge's verdict

**Ruling for 2026-12-18: the gate approved nothing; apply nothing, recommend nothing, retire nothing.**

Verify re-ran every backtest: all reproduce. The bar for 32 ideas tried (z = 2.96) checks out.

**Gate.** All 9 ideas screened out; none waiting, none a copy, so nothing new trades in PAPER. Closest was T0026 (NR breakout): +0.074R development over 371 trades but -0.456R validation over 31 trades, combined lower bound -0.139R (BACKTEST). It is a near-repeat of T0017 (same entry, only holding and target changed; same +0.074R development, BACKTEST): a wasted trial that raises the bar. T0024 and T0027 are one idea with two regime filters (-0.010R and -0.019R development, BACKTEST). Every idea lost on validation (-0.233R to -0.51R, BACKTEST); they only 'beat' the current model there because it was worse (-0.567R, BACKTEST).

**Desk.** The replay is +0.0% in three of four years (BACKTEST) because fill-ins are blocked while the scoring model is losing and nothing is approved. No variant won more than 1 of 4 windows; none is auto-applicable. K1 and K2 break your 5-position minimum, and K2's cash limit of 25% is already the current setting (identical replay, +1.0% average, BACKTEST).

**PAPER.** Only LT.NS, 116 shares at Rs 4,293.43, +Rs 3,041 unrealized; 89.97% cash.

Promoted to PAPER: none · Retired: none

Members (revealed): A = openrouter/nvidia/nemotron-3.5-lightning:free, B = openrouter/z-ai/glm-5.3:free, C = openrouter/nvidia/nemotron-3-ultra-550b-a55b:free, D = openrouter/google/gemma-4-26b-a4b-it:free
