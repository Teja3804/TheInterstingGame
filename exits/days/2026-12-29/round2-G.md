Member H’s weakest conclusion is that the “loss limit or contract end” bucket is a clear exit mistake and that extending the hold with a profit target is the logical next step. H cites the +0.84% 20-day drift after those exits versus only +0.19% from the replacement. But the exact combinations H proposes are in today’s tests and they fail: X048 (max_hold=21, target_r=1.5) is −0.11%/month versus the current rule (t −1.1), and X049 (max_hold=21, stop_atr=3.5) is +0.01%/month (t +0.1). Neither beats the current rule. So the “logical next step” has already been tested and is flat or worse. It is also inconsistent to call a bucket that exits at an average +1.39% profit a “loss limit” mistake. The post-exit drift is real, but holding one extra session does not capture a 20-session drift, and the replacement edge for that bucket is still positive.

What the results teach about WHY exits go wrong:

- Exits are not systematically too early. After nearly every exit the stock drifts up, yet the replacement beats the sold stock by roughly +0.3% over 20 sessions (+0.41% for rank-faded). The edge is rotation, not holding.
- The real failure mode is the stop-reached bucket: 616 trades peak at only +1.62%, close at −9.16% (the worst point), and keep falling after exit (−0.47% at 20d). The stop is hit at the worst point on names that never work. Wider stops do not fix this—stop_atr=3.5 was tested flat (+0.01, t +0.1)—so the problem is selection, not the exit level.
- Non-rank exits such as time limit and contract end show post-exit drift, but max_hold=21 with target_r=1.5 or stop_atr=3.5 underperformed or was flat, meaning the drift is not reliably capturable by holding one more session.
- Since 2024 the post-exit drift has widened (+0.75% at 20d, t=3.3), yet slower-exit rules remain flat or worse because replacements earn more. The daily re-ranking edge is intact; trying to outwait the model does not add value.

Two untested, reason-driven changes follow from this:

```json
{"rule": {"cooldown": 5}, "why": "Stop-reached trades close at -9.16% after peaking at only +1.62% and keep falling after exit (-0.47% at 20d), so re-opening the same side soon after a stop risks repeating the loss. Cooldown=5 alone is untested; X047 bundled it with max_hold=21, which underperformed (-0.17 vs current, t -1.7)."}
```

```json
{"rule": {"unranked": 2}, "why": "Unranked is the least explored setting. When a stock drops out of the ranking universe the model has no signal; closing after one unranked evening may exit on a single noisy evening. Two evenings preserves the replacement edge seen in rank-faded exits (+0.41% at 20d) while avoiding premature exits on temporary gaps."}
```