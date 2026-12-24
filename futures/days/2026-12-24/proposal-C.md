**Idea 1 — market_direction**

Reason: Shorts have struggled because they are often taken in a large-cap universe that drifts upward; restricting shorts to periods when Nifty is below its medium-term average aligns the short side with the trend. Longs are only taken when the index is above its average, avoiding long exposure in weak markets.

What would prove it wrong: If validation shows the short leg still loses while Nifty is below its average, or if the combined return is negative and the win rate does not improve versus the current trial.

```json
{
 "family": "market_direction",
 "params": {
  "window": 63
 },
 "exits": {
  "stop_atr": 2.5,
  "target_r": 3,
  "max_hold": 15
 },
 "hypothesis": "Trading only with the Nifty trend—longs in strength above the average, shorts in weakness below it—should improve both legs by avoiding counter-trend trades."
}
```

**Idea 2 — strong_dip**

Reason: Strong stocks that dip during the week often resume their uptrend, while weak stocks that bounce often fail; this trades pullbacks within an existing trend on both sides. It explicitly shorts weakness after a temporary bounce, which may reduce the structural short bias seen in prior tests.

What would prove it wrong: If strong stocks continue to fall after the weekly dip and weak stocks continue to rise after the bounce, making both legs negative in validation.

```json
{
 "family": "strong_dip",
 "params": {
  "lookback": 126,
  "share": 0.1
 },
 "exits": {
  "stop_atr": 2.5,
  "target_r": 3,
  "max_hold": 15
 },
 "hypothesis": "Buy strong stocks on a weekly dip and short weak stocks on a weekly bounce because trends tend to resume after short-term pullbacks."
}
```

**Idea 3 — macd_turn**

Reason: A MACD histogram sign change is a parameter-free signal of momentum regime change, so it avoids the data-mining problem from testing many parameter combinations. Entering in the new direction at the next open captures the early leg of a trend reversal on both sides.

What would prove it wrong: If the signal produces frequent whipsaws in sideways markets and validation returns are negative or the win rate falls below breakeven after charges.

```json
{
 "family": "macd_turn",
 "params": {},
 "exits": {
  "stop_atr": 2,
  "target_r": 3,
  "max_hold": 10
 },
 "hypothesis": "A MACD histogram sign change marks a shift in momentum, so entering in the new direction at the next open should capture the early leg of a trend change."
}
```