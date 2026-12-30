These are paper-trade backtest proposals only; none are a promise of returns or advice to trade with real money.

**Idea 1**  
Reason: In a rising Nifty, large caps extended far above their short-term average usually keep attracting momentum buyers, while those far below it continue to lag, so trading the extension in both directions captures trend persistence rather than mean reversion.  
Falsified if: the validation period is negative or the short side loses more than the long side gains.

```json
{
 "family": "average_gap",
 "params": {
  "window": 20,
  "gap_pct": 8,
  "follow": 1,
  "market": 3
 },
 "exits": {
  "stop_atr": 2.5,
  "target_r": 3,
  "max_hold": 12
 },
 "hypothesis": "Stocks at least 8% from their 20-session average in a rising market continue in the direction of the deviation."
}
```

**Idea 2**  
Reason: Seasonal relative strength tends to repeat because fund flows and earnings calendars cluster at the same time each year, so buying the best seasonal performers and shorting the worst in falling markets can profit on both legs.  
Falsified if: validation is negative or shorts do not contribute positive profit.

```json
{
 "family": "season",
 "params": {
  "days": 20,
  "share": 0.1,
  "market": 4
 },
 "exits": {
  "stop_atr": 2.5,
  "target_r": 3,
  "max_hold": 15
 },
 "hypothesis": "Stocks that historically beat the market over the next 20 sessions at this time of year repeat that relative performance in falling markets."
}
```

**Idea 3**  
Reason: The most volatile stocks that have moved at least 10% from their 5-session average in a falling market tend to keep moving in that direction, so following the break in both directions exploits momentum in high-swing names.  
Falsified if: validation is negative or the short side loses money.

```json
{
 "family": "unpredictable",
 "params": {
  "share": 0.3,
  "gap_pct": 10,
  "follow": 1,
  "market": 4
 },
 "exits": {
  "stop_atr": 2,
  "target_r": 3,
  "max_hold": 10
 },
 "hypothesis": "High-volatility stocks extended at least 10% from their 5-session average in a falling market continue in the direction of the move."
}
```