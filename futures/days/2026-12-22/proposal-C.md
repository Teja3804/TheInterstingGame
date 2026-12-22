**Idea 1 — momentum_skip**

Reason: Intermediate-term momentum is a durable anomaly, and dropping the latest 21 sessions avoids entering on short-term climax or panic that often reverses within a month.  
It would be wrong if: the skipped-window version does not beat raw momentum on the same universe and the short leg loses money after charges in both development and validation.

```json
{
 "family": "momentum_skip",
 "params": {
  "lookback": 126,
  "share": 0.15
 },
 "exits": {
  "stop_atr": 2.5,
  "target_r": 3,
  "max_hold": 15
 },
 "hypothesis": "Stocks ranked by momentum over the last six months excluding the most recent month continue their intermediate trend while avoiding short-term overreaction."
}
```

**Idea 2 — reversal**

Reason: Over very short windows, large-cap stocks tend to overreact to single-stock news, creating a mean-reversion opportunity in both directions that fades within a few weeks.  
It would be wrong if: the strategy cannot hold its own during strong trending markets or the short side is repeatedly squeezed above the stop, showing no short-term reversal edge.

```json
{
 "family": "reversal",
 "params": {
  "lookback": 10,
  "share": 0.15
 },
 "exits": {
  "stop_atr": 2,
  "target_r": 2.5,
  "max_hold": 10
 },
 "hypothesis": "The biggest losers over the last ten sessions bounce and the biggest winners fade as short-term overreaction reverses."
}
```

**Idea 3 — trend_pullback**

Reason: Entries timed to RSI extremes in the direction of a medium-term trend improve the reward-to-risk of trend following and can be applied symmetrically to longs in uptrends and shorts in downtrends.  
It would be wrong if: the RSI condition adds no edge over a plain moving-average filter and validation drawdowns exceed the current trial’s worst month, indicating the filter is just curve-fitting.

```json
{
 "family": "trend_pullback",
 "params": {
  "trend": 63,
  "dip": 30
 },
 "exits": {
  "stop_atr": 2,
  "target_r": 3,
  "max_hold": 15
 },
 "hypothesis": "Buying pullbacks above the 63-session average and selling rallies below it captures trend continuation at better prices than breakouts."
}
```