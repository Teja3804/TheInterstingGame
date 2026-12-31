**Idea 1: market_direction**  
Reason: Shorts have lost money in most tests because they fight the prevailing uptrend in Indian equities; restricting longs to Nifty-above-average regimes and shorts to Nifty-below-average regimes aligns each side with the market’s trend.  
Falsified if: the regime filter adds too much lag/whipsaw, or shorts still lose in bear regimes because individual stock futures lack downside momentum.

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
 "hypothesis": "Regime-filtered long/short avoids fighting the index trend, letting shorts work in genuine downtrends."
}
```

**Idea 2: average_cross**  
Reason: A fast MA crossing a slow MA after ≥10 sessions on the other side is a classic trend-following signal with economic basis in trend persistence; it has not been tested at all and should profit on both sides.  
Falsified if: the crossover lag exceeds the 3–21 session holding window, or Indian stock futures trend too weakly for MA crossovers to add value.

```json
{
 "family": "average_cross",
 "params": {
  "fast": 10,
  "slow": 50,
  "follow": 1,
  "market": 0
 },
 "exits": {
  "stop_atr": 2.5,
  "target_r": 3,
  "max_hold": 15
 },
 "hypothesis": "Trend-following crossover captures persistent moves on both sides within the holding period."
}
```

**Idea 3: momentum**  
Reason: Plain 63-session momentum (without the 21-session skip) tests whether the short-term reversal that motivates momentum_skip actually hurts more than it helps in this universe; academic evidence supports intermediate momentum on both sides.  
Falsified if: the recent-month reversal dominates, making plain momentum underperform momentum_skip on validation.

```json
{
 "family": "momentum",
 "params": {
  "lookback": 63,
  "share": 0.1
 },
 "exits": {
  "stop_atr": 2.5,
  "target_r": 3,
  "max_hold": 15
 },
 "hypothesis": "Intermediate momentum without the skip captures stronger continuing trends on both long and short sides."
}
```