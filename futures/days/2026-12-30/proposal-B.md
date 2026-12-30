**Idea 1: Seasonality with trend-aligned market filter**  
The best validation result so far (T0024, 2.9%/month) used seasonality with no market filter. Restricting longs to rising markets (market=3) and shorts to falling markets (market=4) should amplify the seasonal edge by aligning with the prevailing trend, while the `days=10` window keeps the signal timely.  
*Falsified if*: validation return drops below 1%/month or the long/short split shows one side losing money.

```json
{
 "family": "season",
 "params": {
  "days": 10,
  "share": 0.15,
  "market": 3
 },
 "exits": {
  "stop_atr": 2.5,
  "target_r": 3,
  "max_hold": 12
 },
 "hypothesis": "Seasonal patterns strengthen when traded in the direction of the medium-term market trend."
}
```

**Idea 2: Sector spread with wider divergence threshold**  
The single sector_spread test (gap_pct=5, lookback=15) lost money. A wider gap (8%) over a longer lookback (25 sessions) filters for more extreme, less noisy relative mispricings within sectors, where fundamental reversion pressure is stronger.  
*Falsified if*: validation return is negative or the number of signals drops below ~200 trades (too sparse).

```json
{
 "family": "sector_spread",
 "params": {
  "lookback": 25,
  "gap_pct": 8
 },
 "exits": {
  "stop_atr": 2.5,
  "target_r": 3,
  "max_hold": 15
 },
 "hypothesis": "Larger relative deviations within a sector over a month represent clearer mean-reversion opportunities."
}
```

**Idea 3: Momentum skip with concentrated portfolio**  
Momentum_skip (126-day, share=0.15) validated at 1.1%/month. Reducing share to 0.10 concentrates capital in the most extreme deciles, where momentum signals are theoretically strongest and capacity constraints (2-4 positions) are naturally respected.  
*Falsified if*: validation return falls below 0.5%/month or win rate drops below 50%.

```json
{
 "family": "momentum_skip",
 "params": {
  "lookback": 126,
  "share": 0.1
 },
 "exits": {
  "stop_atr": 2.5,
  "target_r": 3,
  "max_hold": 15
 },
 "hypothesis": "The strongest momentum signals reside in the most extreme deciles; concentration captures them better than diversification."
}
```