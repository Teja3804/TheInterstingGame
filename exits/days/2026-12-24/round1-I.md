Exits go wrong chiefly through stop-loss hits, which trigger at -9.15% with negative post-exit drift (-0.33 at 20d) and leave the replacement strategy underperforming, meaning you lose on the original trade without recovery. Exiting at a loss also proves premature, with trades leaving at -3.80% and only mild post-exit drift (+0.18 at 20d), while time-limit and profit-taking exits show positive drift, indicating the system favors deterministic or longer-held exits over aggressive stops.

```json
{"rule": {"stop_atr": 4.5}, "why": "Stop exits show negative post-exit drift (-0.33 at 20d) and trades exit at -9.15% while the replacement underperforms; widening the ATR stop reduces forced exits, letting trades breathe and the replacement capture more alpha."}
```

```json
{"rule": {"confirm": 2}, "why": "Left-the-ranking and since-2024 exits exhibit strong long-term positive drift (+1.06 and +0.71 at 20d); confirming exits after 2 days filters noise and lets the replacement strategy profit from confirmed moves rather than premature closures."}
```