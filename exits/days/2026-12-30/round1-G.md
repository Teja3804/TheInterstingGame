The exits are mostly not going wrong: the dominant “rank faded” exits are well timed, because the replacement beats the sold stock by +0.37/+0.45/+0.40% at 5/10/20 sessions (t 4.8/4.4/3.0). The weak spot is “stop reached”: those exits average -9.20% after a best of +1.58%, and the replacement is slightly worse at 5 sessions (-0.13%), though the sold stock keeps falling at 10/20 sessions, so the stop is not too early. “Left the ranking” and “time limit” show the sold stock rising afterward, but the replacement does not beat it at 20 sessions and the samples are small, so that is not strong evidence for slower exits.

```json
{"rule": {"keep_rank": 0.7, "swap_lead": 0.3}, "why": "Rank-faded swaps are the profitable exits; a slightly stricter rank plus a higher swap hurdle should cut marginal swaps without slowing the good ones."}
```

```json
{"rule": {"stop_atr": 2.5, "target_r": 2.0}, "why": "Stop-reached is the only exit group with negative post-exit drift; a tighter stop and a higher target than the failed 0.5/1.5 tests may improve the loss/winner trade-off."}
```