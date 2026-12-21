# Strategy lab, 2026-12-21 (India)

Research only. **BACKTEST** = development period up to 2025-12-09; validation up to 2026-06-15; the final test period from 2026-06-16 is never shown to the models. **PAPER** = simulated forward from the date an idea was frozen. Today's list of large companies flatters past results (survivorship bias). Nothing here is advice or a trade.

Latest candle: 2026-12-21 · Nifty 50 regime: Bullish · ideas tried in total: 317 · members: A, B, C, D

## Desk review of the paper account

**Judge's message:** Nothing approved today: 6 ideas, all screened out (best lower bound -0.080R, BACKTEST). Weekend sweeps ran 279 code-made ideas plus re-tests; 11 cleared the history bar and all 11 lost on the unseen final period (-0.028R to -0.207R, BACKTEST). That is the gate working, not a bug. PAPER: account Rs 49,99,004 (-0.02%), one holding LT.NS (-Rs 996), 90.05% cash; idle cash goes into the Nifty 50 index fund at the 22 Dec open (15,027 units queued). Desk: no rule change won most years; nothing applied or recommended. Member D misread V4's +9.0% as the latest year (it was 2023-24; latest -0.5%, BACKTEST).

Rule change applied to the paper account: none.

Computed by the code (BACKTEST replays of the paper rules, one-year windows, newest first):

- Current paper rules, replayed (BACKTEST), newest year first: 2025-12→2026-12 -0.5% (Nifty -1.2%), 2024-12→2025-12 +6.0% (Nifty +5.1%), 2023-12→2024-12 +6.0% (Nifty +17.5%), 2022-12→2023-12 +2.2% (Nifty +12.0%).
- No tested change beat the current rules in most years.
- Biggest average gain: no fill-ins (+5.1% a year vs +3.4%), but it beat the current rules in only 2 of 4 years and breaks your rules (no fill-ins: cash can stay above your max_cash_pct and holdings below your minimum).

| Id | Change | 2025-12→2026-12 | 2024-12→2025-12 | 2023-12→2024-12 | 2022-12→2023-12 | Won | Avg | Avg worst fall | Your rules |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|
| V0 | current settings | -0.5% | +6.0% | +6.0% | +2.2% | 0/4 | +3.4% | 12.2% | inside |
| V1 | fill-ins only at the minimum score | -0.5% | +6.0% | +6.1% | +2.2% | 1/4 | +3.5% | 12.2% | breaks: fill-ins only at the minimum score: cash and holdings rules can be missed |
| V2 | no fill-ins | -0.5% | +6.0% | +10.6% | +4.2% | 2/4 | +5.1% | 12.3% | breaks: no fill-ins: cash can stay above your max_cash_pct and holdings below your minimum |
| V3 | stop at 3x ATR | -0.5% | +6.0% | +4.6% | +1.8% | 0/4 | +3.0% | 12.5% | inside |
| V4 | target at 3R | -0.5% | +6.0% | +9.0% | +1.3% | 1/4 | +4.0% | 12.3% | inside |
| V5 | hold at most 10 sessions | -0.5% | +6.0% | +2.6% | +3.4% | 1/4 | +2.9% | 12.6% | inside |
| V6 | defensive at 4% drawdown | -0.5% | +6.0% | +4.5% | +2.5% | 1/4 | +3.1% | 12.3% | inside |
| K1 | member C: wider than the fixed 2x ATR stop but tighter than the failed 3x test, to reduce whipsaws in volatile Indian stocks without giving back too much | -0.5% | +6.0% | +6.6% | +2.1% | 1/4 | +3.5% | 12.0% | inside |
| K2 | member D: reduces cash drag from 90% to force capital deployment, aiming for consistent yearly outperformance over Nifty in most periods | -0.5% | +6.0% | +9.5% | +3.8% | 2/4 | +4.7% | 12.3% | breaks: max_cash_pct 40 is above your 25 |

Nifty 50 per window: -1.2%, 5.1%, 17.5%, 12.0%. A change the judge may apply by itself must stay inside your rules, win most windows and not deepen the average worst fall; anything else needs your OK.

Members' desk notes (OPINION):

- **C:** Keep the paper account settings unchanged. No replayed variant beat the current rules in most years; the higher-return variants (no fill-ins, lower cash limit) break your cash and holding rules, and K1/K2 add no consistent edge. Cash is 90.05% with one holding, but the replay does not support changing rules to deploy it.
- **D:** Applying V4 (target_r_multiple=3) shifts the latest-year return to +9.0% while preserving all cash and holding limits, unlike K1/K2 which break rules. This rule-compliant tweak improves annual outperformance without risk violations, making it the single most impactful change from the available variants.

Members would apply: D → V4

## Current scoring model (BACKTEST, development period)

6945 trades · expectancy 0.059R · profit factor 1.113 · win rate 0.422 · by year {'2009': 0.269, '2010': 0.019, '2011': -0.332, '2012': -0.097, '2013': 0.07, '2014': 0.195, '2015': -0.271, '2016': -0.121, '2017': 0.098, '2018': -0.008, '2019': -0.096, '2020': 0.135, '2021': 0.166, '2022': -0.082, '2023': 0.314, '2024': 0.122, '2025': -0.127}

## Today's ideas (BACKTEST, development period)

| Id | By | Idea | Trades | Expectancy | vs current | PF | Top-3 share | Validation | vs current (validation) | Votes |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| T0312 | C | `volatility_squeeze(lookback=126,squeeze_pct=0.1,window=20)|regime=bullish_only|min_score=-|exec=max_holding_sessions=15,stop_atr_multiple=2,target_r_multiple=2` | 1881 | 0.007R | -0.052R | 1.015 | 0.207 | -0.375R (46) | -0.173R | 0 |
| T0313 | C | `near_high(exit_window=20,within_pct=2)|regime=not_bearish|min_score=-|exec=max_holding_sessions=15,stop_atr_multiple=2,target_r_multiple=2` | 4377 | 0.022R | -0.037R | 1.047 | 0.179 | -0.346R (136) | -0.144R | 0 |
| T0314 | C | `macd_cross()|regime=bullish_only|min_score=-|exec=max_holding_sessions=21,stop_atr_multiple=2,target_r_multiple=2` | 6282 | -0.014R | -0.073R | 0.967 | 0.235 | -0.226R (231) | -0.024R | 0 |
| T0315 | D | `volatility_squeeze(lookback=120,squeeze_pct=0.1,window=20)|regime=not_bearish|min_score=-|exec=max_holding_sessions=20,stop_atr_multiple=2,target_r_multiple=2` | 2164 | 0.003R | -0.056R | 1.005 | 0.238 | -0.42R (47) | -0.218R | 0 |
| T0316 | D | `nr_breakout(n=5,trend_window=30)|regime=bullish_only|min_score=-|exec=max_holding_sessions=15,stop_atr_multiple=1.5,target_r_multiple=2.5` | 5241 | -0.011R | -0.07R | 0.981 | 0.216 | -0.426R (172) | -0.224R | 0 |
| T0317 | D | `relative_strength(enter_above=5,exit_below=-2,lookback=63)|regime=bullish_only|min_score=-|exec=max_holding_sessions=10,stop_atr_multiple=2,target_r_multiple=2` | 7562 | 0.012R | -0.047R | 1.027 | 0.155 | -0.136R (210) | 0.066R | 0 |

- **T0312**: volatility_squeeze (lookback = 126, squeeze_pct = 0.1, window = 20): Enter on a close above the upper Bollinger band (`window` sessions, 2 deviations) when the band width was in its lowest `squeeze_pct` share of the last `lookback` sessions within the previous 5 sessions; exit below the middle band. Entry filter: only when the Nifty 50 regime is bullish only. Own exits: max_holding_sessions = 15, stop_atr_multiple = 2, target_r_multiple = 2. Hypothesis: Volatility contractions in Indian large caps tend to resolve into directional breakouts that fit a one-week-to-one-month hold.
- **T0313**: near_high (exit_window = 20, within_pct = 2): Enter when the close is within `within_pct`% of the previous 250-session high and above its 50-session average; exit when the close falls below its `exit_window`-session average. Entry filter: only when the Nifty 50 regime is not bearish. Own exits: max_holding_sessions = 15, stop_atr_multiple = 2, target_r_multiple = 2. Hypothesis: Indian stocks within 2% of their 250-session high and above their 50-session average continue higher as momentum capital enters.
- **T0314**: macd_cross (no parameters): Enter when the MACD histogram turns positive; exit when it turns negative. Entry filter: only when the Nifty 50 regime is bullish only. Own exits: max_holding_sessions = 21, stop_atr_multiple = 2, target_r_multiple = 2. Hypothesis: MACD histogram crossovers capture medium-term momentum shifts in Indian large caps without curve-fitting parameters.
- **T0315**: volatility_squeeze (lookback = 120, squeeze_pct = 0.1, window = 20): Enter on a close above the upper Bollinger band (`window` sessions, 2 deviations) when the band width was in its lowest `squeeze_pct` share of the last `lookback` sessions within the previous 5 sessions; exit below the middle band. Entry filter: only when the Nifty 50 regime is not bearish. Own exits: max_holding_sessions = 20, stop_atr_multiple = 2, target_r_multiple = 2. Hypothesis: Indian stocks often compress volatility before earnings or F&O expiry, leading to sharp mean-reverting moves suitable for 1-4 week holds.
- **T0316**: nr_breakout (n = 5, trend_window = 30): Narrow-range breakout. Yesterday's range (high - low) was the narrowest of the last `n` sessions and today's close is above yesterday's high, with the close above its `trend_window`-session average; exit when the close falls below that average. Entry filter: only when the Nifty 50 regime is bullish only. Own exits: max_holding_sessions = 15, stop_atr_multiple = 1.5, target_r_multiple = 2.5. Hypothesis: Narrow-range days followed by closes above prior high capture institutional accumulation in large-cap Indian stocks, yielding 1-3 week trends.
- **T0317**: relative_strength (enter_above = 5, exit_below = -2, lookback = 63): Enter when the stock beat the Nifty 50 by more than `enter_above` percentage points over `lookback` sessions and the gap is wider than 5 sessions ago; exit when the gap is below `exit_below` points (lower than `enter_above`). Entry filter: only when the Nifty 50 regime is bullish only. Own exits: max_holding_sessions = 10, stop_atr_multiple = 2, target_r_multiple = 2. Hypothesis: With Nifty 50 in bullish regime, capturing stocks that outperform by >5pp over 63 sessions filters quality momentum in large-cap Indian equities for short-term swing trades.

## Risk desk approval gate

Ideas tried so far: 369. Edge bar: development + validation average R minus 3.64 standard errors must be above zero (the multiplier rises with every idea tried). Final-test results below were never shown to the models.

- **T0312** `volatility_squeeze(lookback=126,squeeze_pct=0.1,window=20)|regime=bullish_only|min_score=-|exec=max_holding_sessions=15,stop_atr_multiple=2,target_r_multiple=2`: **screened out** (1931 trades, average -0.0006R, lower bound -0.1428R). Failed: edge bar for 369 tests counted (ideas tried plus re-tests): mean R - 3.64 x standard error (trades grouped by entry week) above 0 (lower bound -0.143R); beats the current model on development by at least 0R (-0.052); beats the current model on validation by at least 0R (-0.173).
- **T0313** `near_high(exit_window=20,within_pct=2)|regime=not_bearish|min_score=-|exec=max_holding_sessions=15,stop_atr_multiple=2,target_r_multiple=2`: **screened out** (4518 trades, average 0.0112R, lower bound -0.0892R). Failed: edge bar for 369 tests counted (ideas tried plus re-tests): mean R - 3.64 x standard error (trades grouped by entry week) above 0 (lower bound -0.089R); beats the current model on development by at least 0R (-0.037); beats the current model on validation by at least 0R (-0.144); at least 50% of years positive (39%).
- **T0314** `macd_cross()|regime=bullish_only|min_score=-|exec=max_holding_sessions=21,stop_atr_multiple=2,target_r_multiple=2`: **screened out** (6540 trades, average -0.0208R, lower bound -0.1171R). Failed: edge bar for 369 tests counted (ideas tried plus re-tests): mean R - 3.64 x standard error (trades grouped by entry week) above 0 (lower bound -0.117R); beats the current model on development by at least 0R (-0.073); beats the current model on validation by at least 0R (-0.024); at least 50% of years positive (39%).
- **T0315** `volatility_squeeze(lookback=120,squeeze_pct=0.1,window=20)|regime=not_bearish|min_score=-|exec=max_holding_sessions=20,stop_atr_multiple=2,target_r_multiple=2`: **screened out** (2216 trades, average -0.005R, lower bound -0.1336R). Failed: edge bar for 369 tests counted (ideas tried plus re-tests): mean R - 3.64 x standard error (trades grouped by entry week) above 0 (lower bound -0.134R); beats the current model on development by at least 0R (-0.056); beats the current model on validation by at least 0R (-0.218); at least 50% of years positive (44%).
- **T0316** `nr_breakout(n=5,trend_window=30)|regime=bullish_only|min_score=-|exec=max_holding_sessions=15,stop_atr_multiple=1.5,target_r_multiple=2.5`: **screened out** (5423 trades, average -0.0239R, lower bound -0.1372R). Failed: edge bar for 369 tests counted (ideas tried plus re-tests): mean R - 3.64 x standard error (trades grouped by entry week) above 0 (lower bound -0.137R); beats the current model on development by at least 0R (-0.07); beats the current model on validation by at least 0R (-0.224); at least 50% of years positive (33%).
- **T0317** `relative_strength(enter_above=5,exit_below=-2,lookback=63)|regime=bullish_only|min_score=-|exec=max_holding_sessions=10,stop_atr_multiple=2,target_r_multiple=2`: **screened out** (7788 trades, average 0.0071R, lower bound -0.08R). Failed: edge bar for 369 tests counted (ideas tried plus re-tests): mean R - 3.64 x standard error (trades grouped by entry week) above 0 (lower bound -0.080R); beats the current model on development by at least 0R (-0.047); at least 50% of years positive (39%).

## Paper-tracked ideas (PAPER, forward from the freeze date)

None yet.

2 busy seat(s) were tried with a backup model (names in seats.json).

Free OpenRouter requests: the lab used 14 today; 46 of the day's allowance left afterwards.

## Judge's verdict

**Ruling for 2026-12-21: the gate approved nothing; apply, recommend and retire nothing.**

Verify re-ran every backtest: all reproduce. Only C and D answered (A and B were rate-limited). The bar for 369 tests counted (z = 3.64) checks out.

**Gate.** All 6 ideas screened out; none waiting, none a copy, so nothing new trades in PAPER. Best lower bound -0.080R (T0317, relative strength; BACKTEST). It is the only idea with a positive validation edge (+0.066R, BACKTEST), but only because the current model was worse there (-0.202R): its own validation average was -0.136R over 210 trades (BACKTEST). T0312 and T0315 are near-repeats of the squeeze idea T0012, already screened out on 19 years; T0314 repeats the losing MACD turn. Near-repeats only raise the bar.

**Re-tests and sweeps since 18 Dec.** 26 old ideas re-tested twice, 178 code-generated and 101 refined ideas: 11 cleared the development + validation bar, all 11 failed the unseen final test (averages -0.028R to -0.207R, BACKTEST). All 11 used a 3x ATR stop or a 4R target with 30-session holds: wider exits fit history, not the final period. The gate worked as designed.

**Desk.** No variant won more than 2 of 4 windows; none is auto-applicable. D's case for V4 misreads the table (+9.0% is the 2023-24 window; latest year -0.5%, BACKTEST).

**PAPER.** LT.NS 116 shares, -Rs 996 unrealized; 90.05% cash, a Nifty index-fund buy queued for 22 Dec.

Promoted to PAPER: none · Retired: none

Members (revealed): A = openrouter/google/gemma-4-31b-it:free, B = openrouter/z-ai/glm-5.3:free, C = openrouter/nvidia/nemotron-3.5-super-vl:free, D = openrouter/nvidia/nemotron-3.5-lightning:free
