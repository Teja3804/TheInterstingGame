Exits are not systematically too early: after nearly every exit the stock drifts up, yet the replacement beats the sold stock by roughly +0.3% over 20 sessions, so the rotation is doing its job. The clearest weakness is the stop-reached bucket—616 trades close at −9.16% after never exceeding +1.62%, and they keep drifting down after exit—so the stop is hit at the worst point on names that never work. Since 2024 exits also occur at only +0.49 while trades reached +3.34, but every slower-exit idea (confirm, slack, trail, wider stop) has already been tested flat or worse because replacements earn more, the answer is not to hold trades longer.

```json
{"rule": {"stop_atr": 2.5}, "why": "Stop-reached trades peak at only +1.62% before closing at −9.16% and keep falling after exit, so 3 ATR gives too much room; cutting at 2.5 ATR preserves capital on names that never work."}
```

```json
{"rule": {"keep_rank": 0.70}, "why": "Rank-faded exits are replaced by candidates that outperform by +0.41% at 20 days, so raising keep_rank from 0.65 to 0.70 exits fading names sooner and captures more of that replacement edge."}
```