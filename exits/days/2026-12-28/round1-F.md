The exits are not wrong because sold stocks collapse afterward; on average they drift up, especially since 2024 (+0.73% over 20 sessions). The damage is concentrated in stop losses, which close at -9.14% while the stock keeps edging down (-0.50% over 20 sessions) and replacements after stops start weakly (-0.28% at 5 sessions), and in time-limit exits, which sell winners at +5.59% that continue drifting (+0.75% over 20 sessions) while the replacement is flat (-0.18% over 20 sessions). Rank-based exits work as intended: the replacement earns more than the sold stock (+0.41% over 20 sessions), so the exit timing itself is not the main leak.

```json
{"rule": {"stop_atr": 2.5}, "why": "Stopped trades close at -9.14% and the stock keeps drifting down (-0.50% over 20 sessions) while replacements after stops start weakly (-0.28% at 5 sessions), so a tighter stop should crystallize smaller losses; wider stops (4–5) were already tried and failed."}
```

```json
{"rule": {"loser_slack": -0.1}, "why": "Losing trades exit at -3.82% on average and barely move afterward (-0.01% over 20 sessions), so closing them a little earlier on rank deterioration should cut losses without giving up a rebound."}
```