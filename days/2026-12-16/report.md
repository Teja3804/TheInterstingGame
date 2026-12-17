# Strategy lab, 2026-12-16 (India)

Research only. **BACKTEST** = development period up to 2025-12-10 (the newest 250 sessions are held back). **PAPER** = simulated forward from the date an idea was frozen. Today's list of large companies flatters past results (survivorship bias). Nothing here is advice or a trade.

Latest candle: 2026-12-16 · Nifty 50 regime: Bullish · ideas tried in total: 11 · members: A, B, C

## Desk review of the paper account

**Judge's message:** Paper rules replayed (BACKTEST) lost in both recent years: -8.0% and -3.4% while Nifty did -0.9% and +4.7%. Last year's losers by signal (BACKTEST): MACD turn -Rs 2.60 lakh over 36 exits, dip in uptrend -Rs 1.38 lakh over 29. No rule tweak fixes it: the 1.5x ATR stop two members wanted averages -0.5% a year vs +0.0% now (BACKTEST). Nothing applied or recommended. Six ideas tested, all worse than the current model on development data (BACKTEST). PAPER: Rs 50 lakh, all cash, one MACD buy (LT, minimum size) queued. Cash sitting idle is intended until something passes the gate.

Rule change applied to the paper account: none.

Computed by the code (BACKTEST replays of the paper rules, one-year windows, newest first):

- Current paper rules, replayed (BACKTEST), newest year first: 2025-12→2026-12 -8.0% (Nifty -0.9%), 2024-12→2025-12 -3.4% (Nifty +4.7%), 2023-12→2024-12 +10.7% (Nifty +19.0%), 2022-11→2023-12 +0.9% (Nifty +8.9%).
- Last year by how the position was opened: strategy signal: 65 exits, -₹4.0 lakh.
- Last year by exit: stop 19× -₹3.5 lakh; exit signal 43× -₹1.5 lakh; target 3× ₹1.1 lakh.
- Worst stocks last year: NTPC.NS -₹63,224, MARUTI.NS -₹62,518, SUNPHARMA.NS -₹60,122. Costs and slippage: ₹78,190.
- No tested change beat the current rules in most years.
- Biggest average gain: stop at 3x ATR (+0.4% a year vs +0.0%), but it beat the current rules in only 1 of 4 years.

| Id | Change | 2025-12→2026-12 | 2024-12→2025-12 | 2023-12→2024-12 | 2022-11→2023-12 | Won | Avg | Avg worst fall | Your rules |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|
| V0 | current settings | -8.0% | -3.4% | +10.7% | +0.9% | 0/4 | +0.0% | 8.0% | inside |
| V1 | fill-ins only at the minimum score | -8.0% | -3.4% | +9.5% | +0.9% | 0/4 | -0.2% | 8.3% | breaks: fill-ins only at the minimum score: cash and holdings rules can be missed |
| V2 | no fill-ins | -8.0% | -3.4% | +4.6% | +0.9% | 0/4 | -1.5% | 7.9% | breaks: no fill-ins: cash can stay above your max_cash_pct and holdings below your minimum |
| V3 | stop at 3x ATR | -10.4% | -4.0% | +8.9% | +6.9% | 1/4 | +0.4% | 8.1% | inside |
| V4 | target at 3R | -9.0% | -3.4% | +10.5% | +2.0% | 1/4 | +0.0% | 8.5% | inside |
| V5 | hold at most 10 sessions | -7.2% | -3.4% | +4.4% | -3.1% | 1/4 | -2.3% | 8.3% | inside |
| V6 | defensive at 4% drawdown | -8.0% | -3.4% | +9.4% | +0.9% | 0/4 | -0.3% | 8.2% | inside |
| K1 | member A: Stops caused 19 losses of ₹3.5 lakh last year while only 3 targets paid ₹1.1 lakh; a 1.5× ATR stop should shrink the average losing exit in these large-cap Indian stocks. | -7.1% | -4.0% | +5.7% | +3.5% | 2/4 | -0.5% | 7.9% | inside |
| K2 | member B: Wider stop reduces whipsaw exits in chop while keeping risk defined; 2.5× ATR not yet tested between current 2× and V3's 3×. | -9.6% | -3.7% | +8.1% | +2.4% | 1/4 | -0.7% | 9.2% | inside |
| K3 | member C: tighter stops and earlier drawdown cutoff limit large yearly losses across windows | -8.0% | -3.4% | +11.1% | +0.9% | 1/4 | +0.1% | 7.9% | inside |

Nifty 50 per window: -0.9%, 4.7%, 19.0%, 8.9%. A change the judge may apply by itself must stay inside your rules, win most windows and not deepen the average worst fall; anything else needs your OK.

Members' desk notes (OPINION):

- **A:** Last year, stops took 19 losses of ₹3.5 lakh while only 3 targets returned ₹1.1 lakh, and the paper account lost 8.0% versus Nifty -0.9%. Tightening the stop to 1.5× ATR (K1) won the most year-windows (2/4), improved the newest year to -7.1%, and raised the oldest to +3.5%. No other variant won more than one window. Apply K1 to shrink average losing exits; do not expect it to fix every year.
- **B:** The paper account has lost money in the two most recent years (-8.0%, -3.4%) while the Nifty was flat or rising; stop-losses generated 19 losing exits totalling ₹3.5 lakh versus only three target hits. Variant K1 (1.5× ATR stop) cuts the latest year’s loss to -7.1% and wins two of four annual windows, directly addressing the dominant loss mechanism without adding complexity.
- **C:** Retain current MACD-turn rules: across 4 yearly windows, the baseline matched or beat every tested variant in return, V1/V2 broke risk controls, and K1/K3/V3 won only 1–2 years. The 2023–24 +10.7% outcome remains unmatched, making a switch unjustified.

Members would apply: A → K1, B → K1

## Current scoring model (BACKTEST, development period)

409 trades · expectancy 0.063R · profit factor 1.118 · win rate 0.435 · by year {'2022': -0.145, '2023': 0.304, '2024': -0.001, '2025': -0.077}

## Today's ideas (BACKTEST, development period)

| Id | By | Idea | Trades | Expectancy | vs current | PF | Top-3 share | Recent year | vs current (recent) | Votes |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| T0006 | A | `sma_trend(window=50)|regime=bullish_only|min_score=55` | 213 | 0.024R | -0.039R | 1.06 | 0.62 | -0.141R (21) | 0.153R | 0 |
| T0007 | A | `breakout(enter=30,leave=15)|regime=not_bearish|min_score=70` | 238 | -0.017R | -0.08R | 0.971 | 0.653 | -0.704R (26) | -0.41R | 0 |
| T0008 | B | `sma_trend(window=50)|regime=not_bearish|min_score=50` | 313 | 0.031R | -0.032R | 1.077 | 0.442 | 0.123R (33) | 0.417R | 0 |
| T0009 | B | `breakout(enter=50,leave=15)|regime=bullish_only|min_score=60` | 238 | 0.001R | -0.062R | 1.002 | 0.719 | -0.741R (21) | -0.447R | 0 |
| T0010 | C | `breakout(enter=30,leave=15)|regime=not_bearish|min_score=45` | 334 | -0.006R | -0.069R | 0.99 | 0.609 | -0.247R (45) | 0.047R | 0 |
| T0011 | C | `dip_in_uptrend(enter_below=15,exit_window=12)|regime=bullish_only|min_score=55` | 296 | -0.005R | -0.068R | 0.981 | 0.435 | -0.136R (27) | 0.158R | 0 |

- **T0006**: sma_trend (window = 50): Enter when the close crosses above its N-session SMA; exit when the close is below it. Entry filter: only when the Nifty 50 regime is bullish only; only when the opportunity score is at least 55. Hypothesis: In a bullish Nifty regime, liquid Indian large caps tend to respect the 50-session SMA, so buying closes above it and selling on closes below captures intermediate trends.
- **T0007**: breakout (enter = 30, leave = 15): Enter on a close above the previous `enter`-session high; exit on a close below the previous `leave`-session low. Entry filter: only when the Nifty 50 regime is not bearish; only when the opportunity score is at least 70. Hypothesis: A 30-session breakout confirmed by a high opportunity score identifies near-term momentum in liquid large caps before the broader trend exhausts.
- **T0008**: sma_trend (window = 50): Enter when the close crosses above its N-session SMA; exit when the close is below it. Entry filter: only when the Nifty 50 regime is not bearish; only when the opportunity score is at least 50. Hypothesis: 50-day SMA captures medium-term institutional trend on large-caps; avoids MACD whipsaws in chop while staying in multi-week moves.
- **T0009**: breakout (enter = 50, leave = 15): Enter on a close above the previous `enter`-session high; exit on a close below the previous `leave`-session low. Entry filter: only when the Nifty 50 regime is bullish only; only when the opportunity score is at least 60. Hypothesis: 50-day breakout in bull regime with quality filter targets sustained momentum; 15-day exit locks gains before mean reversion.
- **T0010**: breakout (enter = 30, leave = 15): Enter on a close above the previous `enter`-session high; exit on a close below the previous `leave`-session low. Entry filter: only when the Nifty 50 regime is not bearish; only when the opportunity score is at least 45. Hypothesis: a moderate-length breakout with regime and score filter captures sustained moves in large-cap Indian stocks while avoiding counter-trend failures
- **T0011**: dip_in_uptrend (enter_below = 15, exit_window = 12): Enter when close > SMA 200 and the 2-session RSI is below `enter_below`; exit when the close is back above its `exit_window`-session SMA. Entry filter: only when the Nifty 50 regime is bullish only; only when the opportunity score is at least 55. Hypothesis: pullback entries with a wider exit SMA and bullish-regime filter offer low-risk participation in trending Indian large-caps

## Paper-tracked ideas (PAPER, forward from the freeze date)

None yet.

3 busy seat(s) were tried with a backup model (names in seats.json).

## Judge's verdict

**Ruling for 2026-12-16: approve nothing (no gate on this day), apply nothing, recommend nothing, retire nothing.**

Verify re-ran the baseline and all six backtests: they reproduce.

Ideas (BACKTEST, development period): all six lose to the current model, from -0.032R (T0008) to -0.080R (T0007). T0008 is the only one with low concentration (top-3 share 0.44) and a better held-back year (+0.123R over 33 trades vs the model's -0.294R, BACKTEST), but 33 trades prove nothing and its development edge is negative. T0006 and T0008 are the same SMA-50 rule with different filters; T0007 and T0010 likewise; they are not independent evidence.

Desk (BACKTEST replays): current rules -8.0%, -3.4%, +10.7%, +0.9% against Nifty -0.9%, +4.7%, +19.0%, +8.9%. No variant is auto-applicable. K1 (1.5x ATR stop), backed by A and B, wins 2 of 4 years but averages -0.5% vs +0.0% and cuts 2023-24 from +10.7% to +5.7%: not an improvement. V3 (3x ATR stop) has the best average (+0.4%) but wins only 1 of 4. Nothing is worth your OK.

Where the losses come from last year (BACKTEST replay): MACD turn 36 exits, -Rs 2.60 lakh; dip in uptrend 29 exits, -Rs 1.38 lakh; stops 19x, -Rs 3.51 lakh. The issue is the entry signals, not the stop width.

11 ideas tried so far; the bar only rises.

Promoted to PAPER: none · Retired: none

Members (revealed): A = openrouter/nvidia/nemotron-3.5-super-vl:free, B = openrouter/nvidia/nemotron-3-ultra-550b-a55b:free, C = openrouter/nvidia/nemotron-3.5-lightning:free
