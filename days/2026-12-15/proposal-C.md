**Idea 1 — Dip buying in an intact uptrend**

Why it might suit these stocks: These are liquid Indian large-caps where a sharp 1–2 session fall while price remains above SMA200 may reflect temporary liquidity pressure rather than a broken long-term trend. The `not_bearish` regime filter avoids applying this in a broad market downtrend. This is deliberately contrarian and distinct from the current score model, whose shown results were unstable by year.

What would prove it wrong: A backtest expectancy at or below zero after costs, profit factor at or below 1, or profits concentrated in only a few stocks or years would contradict the mean-reversion rationale.

```json
{
 "family": "dip_in_uptrend",
 "params": {
  "enter_below": 10.0,
  "exit_window": 5
 },
 "filters": {
  "regime": "not_bearish",
  "min_score": 0
 },
 "hypothesis": "Extreme short-term RSI dips in liquid Indian large-caps that remain above SMA200 may reflect temporary liquidity pressure within an intact uptrend, favouring mean reversion over the next sessions."
}
```

**Idea 2 — 55-session breakout with score confirmation**

Why it might suit these stocks: A close above a prior 55-session high can signal fresh institutional demand and limited overhead supply in liquid large-caps. Requiring a non-bearish regime and an opportunity score of at least 50 seeks confirmation rather than isolated price spikes, while the 20-session low exit provides a slower trend exit than the fixed stop.

What would prove it wrong: Negative expectancy after costs, poor results outside strong market years, or high concentration in a few stocks would show that breakouts in this universe do not reliably continue over the 1-week to 1-month horizon.

```json
{
 "family": "breakout",
 "params": {
  "enter": 55,
  "leave": 20
 },
 "filters": {
  "regime": "not_bearish",
  "min_score": 50
 },
 "hypothesis": "A close above the prior 55-session high during a non-bearish regime may signal fresh institutional demand and reduced overhead supply in liquid Indian large-caps, favouring short-term momentum continuation."
}
```