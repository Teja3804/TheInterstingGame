```json
{
 "family": "breakout",
 "params": {
  "enter": 20,
  "leave": 10
 },
 "filters": {
  "regime": "bullish_only",
  "min_score": 50
 },
 "hypothesis": "Indian large-caps in a confirmed bull market tend to launch sustained trends from 20-day highs; a 10-day low exit captures the typical 1-4 week swing while limiting whipsaw in the current regime."
}
```

```json
{
 "family": "dip_in_uptrend",
 "params": {
  "enter_below": 10,
  "exit_window": 5
 },
 "filters": {
  "regime": "not_bearish",
  "min_score": 40
 },
 "hypothesis": "Quality Nifty 50 names in structural uptrends frequently revert to the mean on 2-day RSI < 10; exiting on a close above the 5-day SMA aligns with the 1-week to 1-month horizon and avoids holding through extended pullbacks."
}
```