Reason: Plain momentum over the last quarter captures persistent relative strength in large Indian caps as institutional money drifts toward outperforming names; a 10% share keeps the short side small because shorts have lost money in most tests.  
What would prove it wrong: Validation returns are negative or the short leg generates more than half of total losses.

```json
{
 "family": "momentum",
 "params": {
  "lookback": 63,
  "share": 0.1
 },
 "exits": {
  "stop_atr": 2,
  "target_r": 3,
  "max_hold": 15
 },
 "hypothesis": "Intermediate-term relative strength persists in large Indian caps as institutional flows chase recent outperformers."
}
```

Reason: A close beyond the prior 20-session high or low signals a genuine supply/demand imbalance in liquid stocks and often starts a short trend; capping hold at 10 sessions avoids giving back gains when the breakout fails.  
What would prove it wrong: Validation win rate falls below 45% or average loss is larger than average win, showing whipsaws dominate.

```json
{
 "family": "breakout",
 "params": {
  "window": 20
 },
 "exits": {
  "stop_atr": 2,
  "target_r": 3,
  "max_hold": 10
 },
 "hypothesis": "Breaks above or below the prior month's range capture emerging trends in liquid large caps before the broader market reacts."
}
```

Reason: Indian large caps show repeatable seasonal relative performance around quarter-ends from institutional window dressing and cash flows, so buying the historically strongest and shorting the weakest at this time of year should capture that flow.  
What would prove it wrong: Validation returns are negative or the edge does not persist across multiple years in the history.

```json
{
 "family": "season",
 "params": {
  "days": 20,
  "share": 0.1,
  "market": 0
 },
 "exits": {
  "stop_atr": 2.5,
  "target_r": 3,
  "max_hold": 15
 },
 "hypothesis": "Seasonal institutional flows create repeatable relative strength and weakness in large Indian caps at this time of year."
}
```