The current trial results show a positive bias toward shorts (higher total profit than longs), which is unusual given the backtest environment's inherent long bias. This suggests that mean-reversion or volatility-based strategies might be more robust than trend-following in this specific simulated environment.

I propose the following three ideas:

1. **Reversal**: Since shorts have performed well in the trial but poorly in trend-based tests (T0003, T0006), a pure short-term mean reversion strategy may capture the "rubber band" effect. It is proven wrong if the win rate drops significantly or if it only profits from longs.

```json
{
 "family": "reversal",
 "params": {
  "lookback": 5,
  "share": 0.1
 },
 "exits": {
  "stop_atr": 2,
  "target_r": 2.5,
  "max_hold": 7
 },
 "hypothesis": "Short-term overextensions in large caps tend to mean-revert quickly."
}
```

2. **Trend Pullback**: This seeks to combine the strength of the long-term trend with a short-term entry dip, potentially avoiding the "buying the top" problem seen in momentum. It is proven wrong if the "dip" is actually the start of a trend reversal.

```json
{
 "family": "trend_pullback",
 "params": {
  "trend": 126,
  "dip": 20
 },
 "exits": {
  "stop_atr": 2,
  "target_r": 3,
  "max_hold": 15
 },
 "hypothesis": "Buying strength on a temporary weakness provides a better risk-reward ratio than chasing momentum."
}
```

3. **Average Gap (Mean Reversion)**: Given the trial's success with shorts, testing a gap-reversion strategy (follow=0) during calm markets may isolate a consistent edge. It is proven wrong if the stocks continue to drift away from the average rather than returning.

```json
{
 "family": "average_gap",
 "params": {
  "window": 20,
  "gap_pct": 8,
  "follow": 0,
  "market": 1
 },
 "exits": {
  "stop_atr": 2.5,
  "target_r": 2,
  "max_hold": 12
 },
 "hypothesis": "Stocks that deviate significantly from their monthly average in a calm market tend to return to the mean."
}
```