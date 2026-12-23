**Idea 1: Breakout**  
Reason: Breakouts near multi-session highs/lows signal resolved momentum in large-cap Indian futures; trading both long closures above and short closures below captures directional conviction while the ATR stop and 3R target keep risk controlled across both sides.  
What would prove it wrong: If more than 55% of breakouts reverse within 3 sessions, triggering stops before targets are hit, or if shorting breakdowns produces a win rate below 35%, making the net edge negative after charges.  

```json
{
 "family": "breakout",
 "params": {
  "window": 30
 },
 "exits": {
  "stop_atr": 2.5,
  "target_r": 3,
  "max_hold": 12
 },
 "hypothesis": "Breakouts capture directional conviction from congestion resolution; shorting symmetric breakdowns balances the edge across long and short sides."
}
```

**Idea 2: MACD Turn**  
Reason: The MACD histogram sign change is a mechanical momentum-shift signal; trading the exact session it flips captures early trend starts on both long and short sides, providing built-in balance without look-ahead bias.  
What would prove it wrong: If histogram turns generate frequent whipsaws where price reverses within 2 sessions, causing consecutive stop-outs and eroding any cumulative edge despite the rule-based entry.  

```json
{
 "family": "macd_turn",
 "params": {},
 "exits": {
  "stop_atr": 2,
  "target_r": 2.5,
  "max_hold": 15
 },
 "hypothesis": "MACD histogram sign change mechanically identifies momentum shifts, providing a balanced long/short entry point without look-ahead bias."
}
```

**Idea 3: Seasonal**  
Reason: Indian large-caps exhibit recurring seasonal tendencies (e.g., year-end buying, monsoon-linked sector rotations); going long seasonal winners and short losers with market-neutral exposure exploits these predictable, time-anchored patterns.  
What would prove it wrong: If seasonal performance shows no statistical significance across the backtest window, or if the edge vanishes when adjusting for market-cap and sector concentration, leaving only random variation.  

```json
{
 "family": "season",
 "params": {
  "days": 10,
  "share": 0.15,
  "market": 0
 },
 "exits": {
  "stop_atr": 2.5,
  "target_r": 3,
  "max_hold": 12
 },
 "hypothesis": "Seasonal tendencies in Indian large-caps cause predictable out/underperformance versus the market at specific times of year, offering a neutral-alpha edge."
}
```