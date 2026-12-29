The exits are mostly doing their job where it matters: **rank-faded exits** are the bulk (5017) and the replacement beats the sold stock by +0.36/+0.43/+0.41 at 5/10/20 sessions (t 4.6/4.1/3.1). **Stop-reached exits** look bad at the exit (-9.14%) but the sold stock keeps falling afterward (-0.50% at 20 sessions), so the stop is not the main error. The weaker exits are **loss-limit/contract-end** and **time-limit**: the sold stock drifts up (+0.69% and +0.75% at 20) while the replacement advantage is small or fades (+0.08% and -0.18% at 20). So the problem is not “we sell winners too soon” broadly; it is that some non-rank exits are neither cutting a continuing decline nor clearly improving the replacement.

```json
{"rule": {"stop_atr": 2.5}, "why": "Stop-reached exits are the only group where the sold stock keeps falling after exit, and wider stops tested worse, so a tighter stop may cut the -9.14% average stop loss sooner."}
```

```json
{"rule": {"winner_slack": -0.2}, "why": "Winners drift up after exit but the replacement still earns more, and the only tested winner_slack was slower and worse, so a faster winner exit is the untested direction."}
```