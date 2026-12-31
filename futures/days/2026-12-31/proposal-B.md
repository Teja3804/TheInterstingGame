**Idea 1 — momentum**  
Reason: Intermediate-term relative strength tends to persist in large Indian stocks as institutional flows and earnings revisions drift in the same direction.  
Falsified if: The top and bottom deciles ranked by 63-session returns show no persistent forward edge after costs over the development period.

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
 "hypothesis": "Intermediate-term winners keep winning and losers keep losing because institutional flows and earnings drift persist."
}
```

**Idea 2 — market_direction**  
Reason: Nifty’s trend dominates large-cap returns, so restricting longs to bullish index regimes and shorts to bearish ones should improve both legs, especially shorting.  
Falsified if: Index-filtered long and short returns are not materially better than unfiltered returns over the development period.

```json
{
 "family": "market_direction",
 "params": {
  "window": 63
 },
 "exits": {
  "stop_atr": 2.5,
  "target_r": 3,
  "max_hold": 12
 },
 "hypothesis": "Trading only with the Nifty regime improves both long and short edge because large caps move with the index."
}
```

**Idea 3 — average_cross**  
Reason: A confirmed crossover after a sustained opposite trend marks a regime change that often persists for several sessions in large-cap names.  
Falsified if: Crosses in either direction do not produce forward returns in the cross direction after costs.

```json
{
 "family": "average_cross",
 "params": {
  "fast": 10,
  "slow": 50,
  "follow": 1,
  "market": 0
 },
 "exits": {
  "stop_atr": 2,
  "target_r": 3,
  "max_hold": 18
 },
 "hypothesis": "A fast average crossing a slow one after a sustained opposite move signals a new trend worth riding."
}
```