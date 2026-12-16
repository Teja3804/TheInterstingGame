**Idea 1 — breakout (medium-term momentum)**  
Why it might suit these stocks: These are large, liquid Indian names where a close above a multi-week high can reflect institutional accumulation; restricting entries to a not-bearish regime avoids fighting the broader trend.  
What would prove it wrong: If the project’s code shows negative expectancy across the development years, especially in 2022 and 2025, or if returns depend on only one or two names rather than broad participation.

```json
{
 "family": "breakout",
 "params": {
  "enter": 55,
  "leave": 20
 },
 "filters": {
  "regime": "not_bearish",
  "min_score": 50
 },
 "hypothesis": "Medium-term breakouts in liquid large-cap Indian stocks can capture momentum continuation when the broad regime is not bearish."
}
```

**Idea 2 — dip_in_uptrend (short-term mean reversion within trend)**  
Why it might suit these stocks: Indian large caps often trend but pull back; buying a two-session RSI dip while price remains above the 200-session SMA attempts to buy short-term weakness within an established uptrend.  
What would prove it wrong: If the code shows a low win rate or negative expectancy, or if stops are hit before price reverts, particularly outside strong bullish regimes.

```json
{
 "family": "dip_in_uptrend",
 "params": {
  "enter_below": 20,
  "exit_window": 10
 },
 "filters": {
  "regime": "bullish_only",
  "min_score": 60
 },
 "hypothesis": "Buying two-session RSI dips in stocks above the 200-session SMA exploits short-term mean reversion within an established uptrend."
}
```