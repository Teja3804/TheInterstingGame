**Weakest conclusion: Member J’s “time-limit leak / rotation timing” claim.**

J treats the time-limit group as evidence that the system rotates “slightly too late or too early” because replacement-minus-sold is **+0.38 / +0.50** at 5/10 sessions. That is too strong for the data:

- The time-limit group is only **168 trades** out of 7620. The replacement-minus-sold t-stats are **+1.4 / +1.4**, not significant, and by 20 sessions the spread is **-0.18 (t -0.3)**. The edge does not persist.
- The sold stock’s post-exit drift is **+0.35 / +0.35 / +0.12 / -0.13 / +0.16 / +0.75** at 1/3/5/10/15/20 sessions. The “+8.97% left on the table” is from best close to exit, not a forward return; the forward drift is modest and noisy.
- **X038 `max_hold=21` is only +0.07 vs current, t +1.2**, and **X035 `max_hold=12` is -0.32, t -2.7**. A t of +1.2 after 95 rules is not evidence of a rotation-timing leak. J’s “one of the few positive t-scores” is exactly the multiple-testing trap.
- The main engine is not time limits. **Rank-faded exits (5017 trades)** have replacement-minus-sold **+0.36 / +0.43 / +0.41** at 5/10/20 sessions, t **4.6 / 4.1 / 3.1**. Time-limit exits are a small, mixed side group.

**What these results teach about why exits go wrong**

- Rank exits are doing their job: the replacement beats the sold stock consistently after rank-faded exits. The system’s edge is rotation out of fading ranks.
- Stop-reached exits are concentrated damage, but not because they are “too early”: they exit at **-9.14%**, the stock keeps falling **-0.50%** over 20 sessions, and the replacement after a stop is weak at 5 sessions (**-0.28%**). Widening stops is not supported; tighter stops tested worse.
- The non-rank forced exits are small and mixed. Time limits are not the main leak. Simple stop/slack/keep-rank tweaks tested today are mostly slightly negative.
- The least-explored settings should be tested only where there is a mechanism. `confirm`, `unranked`, and `loser_slack` have adjacent negative tests; delaying rank exits would likely weaken the one clearly positive mechanism.

I would propose one exploratory rule only, aimed at the giveback in profitable trades, not at delaying rank exits:

```json
{"rule": {"trail": 1.5}, "why": "Profitable exits average +4.17% after a best of +6.11%, while stop-reached exits are -9.14% and keep falling. A loose trail of 1.5 risk units is a targeted test of whether protecting open profit before the full stop helps; it is exploratory, not a proven gain."}
```

No change to `confirm`, `unranked`, or `loser_slack` is justified by these numbers.