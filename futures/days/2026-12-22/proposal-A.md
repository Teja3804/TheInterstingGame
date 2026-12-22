**Idea 1: Blend of medium-term momentum and short-term reversal**  
*Reason:* Combining 63- and 126-session momentum (capturing persistent trends from institutional flows) with a 5-session reversal (capturing overreaction/liquidity provision) diversifies the signal source. The equal-weight rank average reduces dependence on any single factor and naturally produces both long and short candidates with symmetric logic.  
*Falsification:* If the validation period shows longs and shorts still have sharply divergent P&L (e.g., one side loses >50% of the other’s gross profit), the symmetry is illusory.

```json
{
 "family": "blend",
 "params": {
  "share": 0.15
 },
 "exits": {
  "stop_atr": 2.5,
  "target_r": 3,
  "max_hold": 15
 },
 "hypothesis": "Equal-weight blend of 63/126-session momentum and 5-session reversal rank produces symmetric long/short opportunities because it balances trend persistence with mean-reversion overreaction."
}
```

**Idea 2: Mean reversion from medium-term average in calm markets**  
*Reason:* Stocks stretched >5% from their 20-session average in low-volatility regimes (market=0) often revert as institutional algorithms rebalance and short-term liquidity providers step in. The 5% gap filters noise; the 20-session window matches typical rebalancing cycles. Symmetric long-below/short-above rules treat both sides identically.  
*Falsification:* If >60% of validation trades hit the stop before target, the extension is not mean-reverting but trending.

```json
{
 "family": "average_gap",
 "params": {
  "window": 20,
  "gap_pct": 5,
  "follow": 0,
  "market": 0
 },
 "exits": {
  "stop_atr": 2,
  "target_r": 2.5,
  "max_hold": 10
 },
 "hypothesis": "Stocks >5% from their 20-session average in calm markets revert because institutional rebalancing and liquidity provision create symmetric pressure toward the mean."
}
```

**Idea 3: Trend pullback with RSI timing in the direction of the 126-session trend**  
*Reason:* Long-term trends (126-session SMA) reflect fundamental re-rating; 3-session RSI <25 (long) or >75 (short) identifies exhaustion of counter-trend moves, offering better entry risk/reward than breakouts. The 126-session filter aligns with quarterly earnings cycles and mutual-fund positioning. Symmetric RSI thresholds treat both sides equally.  
*Falsification:* If the win rate on shorts remains below 45% in validation while longs exceed 55%, the pullback structure is asymmetric in this universe.

```json
{
 "family": "trend_pullback",
 "params": {
  "trend": 126,
  "dip": 25
 },
 "exits": {
  "stop_atr": 2.5,
  "target_r": 3,
  "max_hold": 18
 },
 "hypothesis": "Pullbacks to 3-session RSI extremes in the direction of the 126-session trend capture institutional re-entry points, giving symmetric long/short setups with favorable risk/reward."
}
```