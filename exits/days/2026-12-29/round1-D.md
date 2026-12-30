The exits are mostly doing their job: the dominant “rank faded” group (5018 exits) is followed by the replacement beating the sold stock by +0.36/+0.43/+0.41% at 5/10/20 sessions, and stop-reached names keep falling after exit (-0.47% at 20d), so stopping them is not premature. The clear leak is in the non-rank exits: “loss limit or contract end” and “time limit” are followed by rebounds of +0.84% and +0.86% at 20d, while the replacement adds only +0.19% and -0.12%; those exits are cutting trades that would have recovered more than the swap. “Left the ranking” is also followed by a +1.32% 20d rebound, but it is small (222) and the replacement is not better at 20d.

```json
{"rule": {"cooldown": 5}, "why": "Stop-reached names keep falling after exit (-0.47% at 20d) and the replacement edge after a stop is negative at 5d, so a short cooldown avoids re-opening a just-stopped loser."}
```

```json
{"rule": {"max_hold": 21, "cooldown": 5}, "why": "Contract-end/time-limit exits rebound more than the replacement (+0.84/+0.86% vs +0.19/-0.12% at 20d), so a one-session longer hold plus cooldown may reduce premature non-rank exits without slowing rank-faded exits."}
```