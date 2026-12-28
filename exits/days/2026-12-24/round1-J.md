The exits go wrong mainly for stop reached and sold at a loss: stop reached trades keep falling after exit and the replacement underperforms, while sold at a loss trades tend to recover after exit. This points to premature exits at adverse stops/losses rather than a problem with winners or rank-faded exits.

```json
{"rule": {"stop_atr": 4.5}, "why": "Stop reached exits show continued downside and replacement underperformance, so widen the stop to reduce premature stop-outs."}
```

```json
{"rule": {"loser_slack": 0.2}, "why": "Sold at a loss exits have positive drift after exit, so allow losing trades to stay longer via loser slack."}
```