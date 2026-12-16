# Strategy lab, 2026-12-15 (India)

Research only. **BACKTEST** = development period up to 2025-12-09 (the newest 250 sessions are held back). **PAPER** = simulated forward from the date an idea was frozen. Today's list of large companies flatters past results (survivorship bias). Nothing here is advice or a trade.

Latest candle: 2026-12-15 · Nifty 50 regime: Bullish · ideas tried in total: 5 · members: A, B, C

## Current scoring model (BACKTEST, development period)

409 trades · expectancy 0.063R · profit factor 1.118 · win rate 0.435 · by year {'2022': -0.145, '2023': 0.304, '2024': -0.001, '2025': -0.077}

## Today's ideas (BACKTEST, development period)

| Id | By | Idea | Trades | Expectancy | vs current | PF | Top-3 share | Votes |
|---|---|---|---:|---:|---:|---:|---:|---:|
| T0001 | A | `breakout(enter=20,leave=10)|regime=bullish_only|min_score=50` | 352 | -0.031R | -0.094R | 0.948 | 0.64 | 0 |
| T0002 | A | `dip_in_uptrend(enter_below=10,exit_window=5)|regime=not_bearish|min_score=40` | 401 | -0.045R | -0.108R | 0.828 | 0.807 | 0 |
| T0003 | B | `breakout(enter=55,leave=20)|regime=not_bearish|min_score=50` | 266 | 0.019R | -0.044R | 1.033 | 0.638 | 0 |
| T0004 | B | `dip_in_uptrend(enter_below=20,exit_window=10)|regime=bullish_only|min_score=60` | 311 | -0.007R | -0.07R | 0.972 | 0.599 | 0 |
| T0005 | C | `dip_in_uptrend(enter_below=10,exit_window=5)|regime=not_bearish|min_score=-` | 523 | -0.056R | -0.119R | 0.787 | 0.835 | 0 |

- **T0001**: breakout (enter = 20, leave = 10): Enter on a close above the previous `enter`-session high; exit on a close below the previous `leave`-session low. Entry filter: only when the Nifty 50 regime is bullish only; only when the opportunity score is at least 50. Hypothesis: Indian large-caps in a confirmed bull market tend to launch sustained trends from 20-day highs; a 10-day low exit captures the typical 1-4 week swing while limiting whipsaw in the current regime.
- **T0002**: dip_in_uptrend (enter_below = 10, exit_window = 5): Enter when close > SMA 200 and the 2-session RSI is below `enter_below`; exit when the close is back above its `exit_window`-session SMA. Entry filter: only when the Nifty 50 regime is not bearish; only when the opportunity score is at least 40. Hypothesis: Quality Nifty 50 names in structural uptrends frequently revert to the mean on 2-day RSI < 10; exiting on a close above the 5-day SMA aligns with the 1-week to 1-month horizon and avoids holding through extended pullbacks.
- **T0003**: breakout (enter = 55, leave = 20): Enter on a close above the previous `enter`-session high; exit on a close below the previous `leave`-session low. Entry filter: only when the Nifty 50 regime is not bearish; only when the opportunity score is at least 50. Hypothesis: Medium-term breakouts in liquid large-cap Indian stocks can capture momentum continuation when the broad regime is not bearish.
- **T0004**: dip_in_uptrend (enter_below = 20, exit_window = 10): Enter when close > SMA 200 and the 2-session RSI is below `enter_below`; exit when the close is back above its `exit_window`-session SMA. Entry filter: only when the Nifty 50 regime is bullish only; only when the opportunity score is at least 60. Hypothesis: Buying two-session RSI dips in stocks above the 200-session SMA exploits short-term mean reversion within an established uptrend.
- **T0005**: dip_in_uptrend (enter_below = 10, exit_window = 5): Enter when close > SMA 200 and the 2-session RSI is below `enter_below`; exit when the close is back above its `exit_window`-session SMA. Entry filter: only when the Nifty 50 regime is not bearish. Hypothesis: Extreme short-term RSI dips in liquid Indian large-caps that remain above SMA200 may reflect temporary liquidity pressure within an intact uptrend, favouring mean reversion over the next sessions.

Rejected proposals: C: already tried: breakout(enter=55,leave=20)|regime=not_bearish|min_score=50

## Paper-tracked ideas (PAPER, forward from the freeze date)

None yet.

## Judge's verdict

**Ruling for 2026-12-15: promote nothing, retire nothing, apply nothing.**

Verify re-ran all six backtests on today's data: they reproduce. This day was produced before the desk review existed, so there are no variants to apply or recommend and no recent-year (holdout) results for the ideas.

All five ideas lose to the current model on the development period (BACKTEST): T0001 -0.031R (-0.094R vs current), T0002 -0.045R (-0.108R), T0003 +0.019R (-0.044R), T0004 -0.007R (-0.070R), T0005 -0.056R (-0.119R). Every one has a top-3 profit share above 0.5 (0.60 to 0.84). All pass the 100-trade count; none passes the edge or concentration guidance.

Why the dip ideas fail: win rates of 0.55 to 0.62 (BACKTEST) but exits on a short SMA after about 4.4 sessions take small wins, while stops take a full 1R. T0005 is T0002 without the score filter, so it is not independent evidence.

The bigger problem is the yardstick. The current model's 0.063R (BACKTEST, 409 trades) rests on 2023 alone (+0.304R); 2022 -0.145R, 2024 -0.001R, 2025 -0.077R. Beating it by 0.05R is a low bar on a weak base, and the paper account's own selection table shows the scoring model at -0.32R per trade over 80 trades entered in the last 365 days (BACKTEST).

Five trials so far; the count only grows from here.

Promoted to PAPER: none · Retired: none

Members (revealed): A = openrouter/nvidia/nemotron-3-ultra-550b-a55b:free, B = openrouter/nvidia/nemotron-3.5-super-vl:free, C = openrouter/meta/muse-ember-1.1:free
