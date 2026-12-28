**Idea 1 — short‑lookback reversal**

Reason: Large‑cap Indian stocks often overreact to a single day’s flow, so the biggest three‑session losers and winners tend to mean‑revert at the next open.  
What would prove it wrong: If the backtest shows the short leg repeatedly stops out before target, or the combined win rate after charges stays below roughly 0.50.

```json
{
 "family": "reversal",
 "params": {
  "lookback": 3,
  "share": 0.1
 },
 "exits": {
  "stop_atr": 2,
  "target_r": 2.5,
  "max_hold": 5
 },
 "hypothesis": "Short-term losers rebound and winners fade within a week because liquidity absorbs one-sided order flow."
}
```

**Idea 2 — average gap mean reversion in calm markets**

Reason: When volatility is low, a stock stretched at least 6% from its 10‑session average is likely extended and reverts as noise clears.  
What would prove it wrong: If calm‑market gaps keep trending and stop‑losses are hit more often than targets on both the long and short sides.

```json
{
 "family": "average_gap",
 "params": {
  "window": 10,
  "gap_pct": 6,
  "follow": 0,
  "market": 1
 },
 "exits": {
  "stop_atr": 2,
  "target_r": 3,
  "max_hold": 10
 },
 "hypothesis": "Prices extended from a short-term average in low-volatility regimes mean-revert as order flow normalizes."
}
```

**Idea 3 — MACD histogram turn**

Reason: A MACD histogram sign change marks a shift in short‑term momentum, giving symmetric entries long on bullish turns and short on bearish turns.  
What would prove it wrong: If sideways price action produces repeated sign changes that trigger stops before any trend develops.

```json
{
 "family": "macd_turn",
 "params": {},
 "exits": {
  "stop_atr": 2,
  "target_r": 3,
  "max_hold": 15
 },
 "hypothesis": "A change in MACD histogram direction signals a shift in short-term momentum that persists long enough to reach a 3R target."
}
```

These are backtest candidates only; none constitute a promise of returns or advice to trade real money.