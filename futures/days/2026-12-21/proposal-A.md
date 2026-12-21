**Idea 1 – sector_spread**  
This strategy exploits intra‑sector mispricing by buying lagging stocks and shorting leading ones within the same sector, betting on sector‑level mean reversion as sentiment shifts. It would be proven wrong if sector momentum is too strong, causing all stocks to move together and eliminating the spread.  

```json
{
 "family": "sector_spread",
 "params": {
  "lookback": 15,
  "gap_pct": 5.0
 },
 "exits": {
  "stop_atr": 2.0,
  "target_r": 3,
  "max_hold": 10
 },
 "hypothesis": "Sector-relative mean reversion captures mispriced stocks that adjust as sector sentiment shifts."
}
```

**Idea 2 – shock_follow**  
By following the direction of one‑day ATR‑volume shocks, the strategy captures momentum after extreme market events, profiting regardless of direction. It would be proven wrong if such spikes are typically mean‑reverting, resulting in losses on both long and short entries.  

```json
{
 "family": "shock_follow",
 "params": {
  "atrs": 2.0
 },
 "exits": {
  "stop_atr": 1.5,
  "target_r": 2.5,
  "max_hold": 15
 },
 "hypothesis": "ATR-volume shocks signal institutional flow alignment that often persists for several sessions, allowing directional profit on both sides."
}
```

**Idea 3 – market_direction**  
Filtering trades by Nifty’s trend aligns long/short bias with the prevailing market regime, improving short‑side expectancy during declines. It would be proven wrong if Nifty direction has no predictive power for individual stock relative performance, adding constraint without enhancing PnL.  

```json
{
 "family": "market_direction",
 "params": {
  "window": 50
 },
 "exits": {
  "stop_atr": 2.0,
  "target_r": 3,
  "max_hold": 12
 },
 "hypothesis": "Market-trend-filtered side selection synchronizes long and short bets with the prevailing regime, enhancing cross-side consistency."
}
```