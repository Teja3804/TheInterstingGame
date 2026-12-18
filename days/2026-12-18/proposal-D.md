DESK NOTE: The paper account is stagnant, returning 0.0% in three of the last four years. The current strategy is failing to capture momentum or mean reversion effectively, as evidenced by the backtest where most breakout and momentum-rank ideas yielded negative expectancy. The only variant showing any significant upside was V4 (target 3R), which yielded +10.1% in 2023 but failed in others. We are currently under-invested or missing entries. We need to increase the aggressiveness of our capital deployment to overcome the drag of costs and slippage, as the current 89.97% cash position provides no growth.

```json
{"knobs": {"normal_invested_pct": 85, "max_positions": 4}, "why": "Increasing the invested percentage and ensuring full utilization of the 4-slot limit helps overcome the drag of transaction costs in a bullish regime."}
```

**Idea 1: Volume-Confirmed Momentum**
Large-cap Indian stocks like RELIANCE.NS and HDFCBANK.NS often exhibit strong trend continuations when volume spikes alongside price breakouts. This combines the `volume_breakout` logic with a trend filter to avoid "fakeouts" on low liquidity. It would be proven wrong if high-volume moves consistently lead to immediate mean reversion rather than continuation.

```json
{
 "family": "volume_breakout",
 "params": {
  "enter": 20,
  "leave": 10,
  "volume_multiple": 1.8
 },
 "filters": {
  "regime": "bullish_only",
  "min_score": 50
 },
 "execution": {
  "stop_atr_multiple": 2,
  "target_r_multiple": 2.5,
  "max_holding_sessions": 15
 },
 "hypothesis": "High-volume breakouts in Nifty 50 constituents often signal institutional accumulation."
}
```

**Idea 2: Mean Reversion in Strong Sectors**
Using `rsi_reversion` specifically when the stock is in a strong sector (via `sector_rotation` logic, though here we use the RSI family) targets temporary pullbacks in leading sectors. This aims to catch the "dip" in a proven uptrend. It would be proven wrong if RSI oversold signals in these stocks lead to prolonged downtrends rather than quick bounces.

```json
{
 "family": "rsi_reversion",
 "params": {
  "period": 5,
  "enter_below": 25,
  "exit_above": 55
 },
 "filters": {
  "regime": "bullish_only"
 },
 "execution": {
  "stop_atr_multiple": 2,
  "target_r_multiple": 2,
  "max_holding_sessions": 10
 },
 "hypothesis": "Strong stocks in bullish sectors often experience short-lived RSI oversold conditions during healthy corrections."
}
```

**Idea 3: High-Conviction Trend Following**
This uses `sma_trend` but applies a high `min_score` filter to ensure we only enter when the project's internal model aligns with the price crossing the SMA. This seeks to filter out the "noise" that caused T0008 and T0006 to underperform. It would be proven wrong if the opportunity score is a lagging indicator that enters trades just as the trend exhausts.

```json
{
 "family": "sma_trend",
 "params": {
  "window": 30
 },
 "filters": {
  "regime": "bullish_only",
  "min_score": 70
 },
 "execution": {
  "stop_atr_multiple": 2,
  "target_r_multiple": 2,
  "max_holding_sessions": 21
 },
 "hypothesis": "Combining price-based trend signals with high opportunity scores reduces the frequency of false trend entries."
}
```