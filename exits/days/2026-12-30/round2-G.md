**Weakest conclusion to attack: Member J’s “3 ATR stop is too tight, widen it.”**

The numbers do not support that. “Stop reached” does show a small next-day rebound of +0.28% (t 1.3), but that is not significant, and by 10/20 sessions the sold stock is still falling: -0.19% / -0.37%. The replacement is not reliably better either: -0.13% at 5 sessions (t -0.4), +0.29% at 10 (t 1.2), +0.15% at 20 (t 0.4). The +0.50% next-day snap-back (t 5.8) belongs to “loss limit or contract end,” not “stop reached”; contract end is not evidence that the stop is too tight. And the direct test, X057 `stop_atr=3.5`, gave -0.00% vs current (t -0.0) with worst fall 29% vs 26%. So the wider stop did not reduce shake-outs in a useful way; it just added drawdown risk. Stop-reached trades look like trades that were bad and kept getting worse, not good trades shaken out at the low.

**What this teaches about why exits go wrong**

The exit desk is mainly a relative-rotation engine, not an absolute-timing engine. “Rank faded” exits are working: the replacement beats the sold stock by +0.37/+0.45/+0.40% at 5/10/20 sessions (t 4.8/4.4/3.0). Slowing those exits is therefore the wrong direction. “Stop reached” is the weak group, but the post-exit drift says the stop is not too early; the problem is that those trades never worked much (best +1.58%) and then lost heavily (-9.20%). The small “left the ranking” and “time limit” groups show the sold stock rising afterward, but the replacement edge fades to about zero at 20 sessions and the samples are small. Today’s tests are all noise: X055 -0.07 (t -0.6), X056 +0.02 (t 0.2), X057 -0.00 (t -0.0). With 109 rules tested, none of these is a reason to change the exit rule.

**Proposed new rule**

```json
{"rule": {"unranked": 2}, "why": "The 222 'left the ranking' exits show the sold stock rising +1.34% over 20 sessions (t 1.6) while the replacement edge is only +0.02% (t 0.0). Requiring two consecutive unranked evenings may avoid one-evening rank gaps without touching the profitable rank-faded rotation. This is a small-sample, low-confidence test, not a proven gain."}
```

I would not propose a second rule. `confirm=2` would delay the rank-faded exits that currently carry the strongest replacement edge, and the tested stop/rank changes are within noise.