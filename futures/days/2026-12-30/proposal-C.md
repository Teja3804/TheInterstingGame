**Idea 1: sector_spread**  
Reason: Within sectors, price gaps often reflect firm-specific news that adjusts as sector sentiment realigns, creating mean-reversion opportunities.  
What would prove it wrong: If gaps persist or widen due to structural sector shifts (e.g., policy changes) rather than temporary mispricing.  
```json
{
 "family": "sector_spread",
 "params": {
  "lookback": 20,
  "gap_pct": 8
 },
 "exits": {
  "stop_atr": 2.5,
  "target_r": 3,
  "max_hold": 12
 },
 "hypothesis": "Sectors cyclically rotate, so when a stock lags peers by at least 8 points over 20 sessions, mean reversion typically occurs as institutional flows realign while the leader faces profit-taking, giving a balanced long/short edge."
}
```

**Idea 2: average_cross**  
Reason: Calm markets filter out noise, making moving average crosses more reliable as trend-starting signals.  
What would prove it wrong: If crosses in calm markets frequently reverse, indicating the signal is false or the market is consolidating rather than trending.  
```json
{
 "family": "average_cross",
 "params": {
  "fast": 7,
  "slow": 35,
  "follow": 1,
  "market": 1
 },
 "exits": {
  "stop_atr": 2.5,
  "target_r": 3,
  "max_hold": 12
 },
 "hypothesis": "In calm markets, a fast-slow moving average cross signals a genuine trend inflection, and trading it in its direction captures the early leg of a new trend before broad participation, exploiting low volatility for cleaner signals."
}
```

**Idea 3: season**  
Reason: Indian large-cap stocks exhibit recurring seasonal patterns tied to the fiscal year and festival periods, creating predictable outperformance and underperformance windows relative to the Nifty.  
What would prove it wrong: If seasonal anomalies have been arbitraged away or depend on one-off events that won't recur.  
```json
{
 "family": "season",
 "params": {
  "days": 12,
  "share": 0.1,
  "market": 3
 },
 "exits": {
  "stop_atr": 2.5,
  "target_r": 3,
  "max_hold": 12
 },
 "hypothesis": "Indian large-cap stocks recur seasonal patterns tied to the fiscal year and festivals, so stocks that historically outperform the Nifty over the next 12 sessions at this calendar time tend to repeat, while underperformers revert, allowing a market-neutral long/short bias."
}
```