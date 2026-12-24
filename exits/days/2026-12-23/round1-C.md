The exits are not wrong on average, but they are too early for winners: after profit-taking the stock keeps rising +0.72% over 20 days (t +3.0), and time-limit exits drift up +0.63% (t +1.1). Rank-faded exits are initially correct (the stock drops for three days) but then mean-revert, while replacing names that left the ranking is harmful because the replacement underperforms (-1.52% at 10 days). Since 2024 every post-exit bucket is positive, so the desk is cutting trends before they finish.

```json
{"rule": {"winner_slack": 0.2, "winner_from": 1.0}, "why": "Profit exits are followed by a +0.72% drift over 20 days, so winning trades should be allowed to rank worse before closing instead of being sold at the first fade."}
```

```json
{"rule": {"trail": 1.0}, "why": "Rank-fade and time-limit exits are followed by strong post-exit drift, so a trailing stop keeps the trade until the price trend gives back one unit of risk instead of closing on a rank or calendar signal."}
```