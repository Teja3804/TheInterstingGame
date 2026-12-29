Exits go wrong mainly when stop orders are hit too early (the “stop reached” category shows large negative returns) and when the time‑limit forces a trade to close before it has fully realised its potential, especially in the “time limit” and “stop reached” groups.

```json
{"rule": {"stop_atr": 4}, "why": "Wider stops reduce premature exits and let profitable trades run longer."}
```

```json
{"rule": {"winner_slack": 0.2}, "why": "Allowing profitable trades to stay a bit longer improves replacement performance and avoids early closures."}
```