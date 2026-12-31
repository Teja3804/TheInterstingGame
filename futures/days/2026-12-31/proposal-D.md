**Idea 1 – sector_spread (mean-reversion focus)**  
Reason: Indian large-cap stocks in the same sector tend to move together, but individual stocks diverge due to earnings, news, or flow imbalances; a gap of ≥10% over 20 sessions often signals an exaggerated move that corrects as sentiment normalises, allowing a profitable long/short pair.  
What would prove it wrong: The 20-session gap shows no mean-reversion and instead widens consistently, or the spread trade loses money after accounting for futures turnover and bid-ask costs in 150 names.  

```json
{
 "family": "sector_spread",
 "params": {
  "lookback": 20,
  "gap_pct": 10
 },
 "exits": {
  "stop_atr": 2.5,
  "target_r": 3,
  "max_hold": 15
 },
 "hypothesis": "Sectors that have underperformed peers by ≥10% over 20 sessions will mean-revert as institutional flows rebalance."
}
```

**Idea 2 – average_cross (trend-follow with market filter)**  
Reason: In jumpy market conditions (market=2), a fast 5-session MA crossing above a slow 35-session MA filters out sideways noise and signals a shift to risk‑on mode; following the cross (follow=1) captures early momentum before the market reverts to range‑bound behaviour.  
What would prove it wrong: Cross signals generate frequent losing trades after the market filter, or the equity curve deteriorates in validation because large‑cap Indian stocks whipsaw excessively around MA turns.  

```json
{
 "family": "average_cross",
 "params": {
  "fast": 5,
  "slow": 35,
  "follow": 1,
  "market": 2
 },
 "exits": {
  "stop_atr": 2,
  "target_r": 3,
  "max_hold": 12
 },
 "hypothesis": "A fast MA crossing above a slow MA in a jumpy market filters noise and provides timely long entries with limited whipsaw."
}
```

**Idea 3 – shock_follow (volume‑confirmed momentum burst)**  
Reason: A one‑day move of ≥1.5 ATR on twice the usual volume typically reflects institutional order flow or algorithmic rebalancing; trading the direction exploits short‑term momentum that often persists for several sessions before mean‑reversion pressure builds.  
What would prove it wrong: Volume‑ATR shocks are followed by immediate same‑day or next‑day reversals, making the strategy unprofitable after slippage and the 2‑la‑kh monthly charge deduction.  

```json
{
 "family": "shock_follow",
 "params": {
  "atrs": 1.5
 },
 "exits": {
  "stop_atr": 1.5,
  "target_r": 2.5,
  "max_hold": 10
 },
 "hypothesis": "High‑volume, high‑ATR one‑day moves signal institutional flow; trading their direction captures brief momentum before reversal."
}
```