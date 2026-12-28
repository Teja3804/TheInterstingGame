average_gap with follow=1 in falling markets targets the documented short-side weakness by exploiting trend continuation when stocks gap far from their recent average, while retaining mean-reversion capability on the long side to balance the portfolio. What would prove it wrong: If `follow=1` in `market=4` consistently produces win rates below 45% on shorts and the long side offers no compensating edge, confirming the project's pattern of short-side underperformance.

```json
{
 "family": "average_gap",
 "params": {
  "window": 12,
  "gap_pct": 6,
  "follow": 1,
  "market": 4
 },
 "exits": {
  "stop_atr": 2.5,
  "target_r": 3,
  "max_hold": 12
 },
 "hypothesis": "In falling Indian large-cap futures, stocks gapping further below their 12-session average accelerate downward, offering profitable shorts, while extreme gaps above average provide mean-reversion longs when the market stabilizes, balancing the ledger."
}
```

macd_turn requires no parameter tuning, making it robust against overfitting; its sign-change logic inherently generates both long and short signals, which is critical given the project's goal of balanced profitability across sides. What would prove it wrong: If validation results show the strategy is dominated by one direction (e.g., >70% of profits from longs only), undermining the dual-purpose objective.

```json
{
 "family": "macd_turn",
 "params": {},
 "exits": {
  "stop_atr": 2,
  "target_r": 3,
  "max_hold": 10
 },
 "hypothesis": "The MACD histogram sign change captures momentum shifts in Indian large-caps with minimal curve-fitting, and because it triggers on both upward and downward moves, it generates roughly equal long and short opportunities that collectively exceed transaction costs."
}
```

seasonal patterns in Indian large-caps often align with calendar cycles and macro regime; filtering by `market=3` (rising) isolates periods where seasonal relative strength/weakness is most persistent, potentially delivering asymmetric returns that offset each other. What would prove it wrong: If out-of-sample testing shows no seasonal signal beyond random chance, or if the `market=3` filter eliminates all viable trade signals, rendering the strategy inert.

```json
{
 "family": "season",
 "params": {
  "days": 15,
  "share": 0.1,
  "market": 3
 },
 "exits": {
  "stop_atr": 2.5,
  "target_r": 3,
  "max_hold": 15
 },
 "hypothesis": "Over a 15-session holding period in a rising macro environment, seasonal winners among Nifty 50 constituents tend to outperform seasonal losers; going long the former and short the latter exploits this predictable seasonal alpha with built-in diversification."
}
```