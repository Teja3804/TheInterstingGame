**Weakest conclusion: Member J’s “exits cut off continuing winners, so the problem is premature rank/confirm/swap exits.”**

That inference is not supported. Positive post-exit drift alone is not evidence of a bad exit, because the replacement may do better. For the dominant exit channel, **rank faded (5015 of 7613 exits, 65.9%)**, the replacement beats the sold stock by **+0.35% at 5d (t +4.6), +0.43% at 10d (t +4.2), +0.44% at 20d (t +3.5)**. Every swap is also positive: **+0.28% / +0.35% / +0.32%** at 5/10/20d. Since 2024 the same pattern holds: replacement-minus-sold **+0.33% / +0.35% / +0.32%**. So the sold stock rising afterward does not mean the exit was premature; the replacement did better.

The direct loosening tests also contradict J’s “premature exit” story: `winner_slack=0.2` is **−0.36%/month, t −2.0**; `confirm=2` is **−0.48, t −2.2**; `swap_lead=0.4` is **−0.29, t −2.1**; `loser_slack=0.2` is **−0.35, t −2.6**. Tightening also does not clearly help: `keep_rank=0.7` is **−0.15, t −1.0**; `max_hold=10` is **−0.25, t −1.8**; `target_r=1` is **−0.07, t −0.4**.

**What this teaches about why exits go wrong:** mostly they do not go wrong in the tested directions. The main rank-faded exit is doing its job on a replacement basis. Stop-reached exits have noisy post-exit drift and no persistent replacement failure; widening `stop_atr` is flat-to-worse. Sold-at-loss recovery is weak. The current rule looks close to a local optimum, and with 77 rules tested, small positive numbers should not be trusted. The one directional clue is that **rank-faded swaps are beneficial and increasing `swap_lead` hurts**, so requiring a 0.2 lead may be delaying good swaps.

I propose one new rule only; I do not see a second change with enough reason behind it.

```json
{"rule": {"swap_lead": 0.1}, "why": "Rank-faded swaps are beneficial on a replacement basis (+0.35/+0.43/+0.44 at 5/10/20d), while raising swap_lead to 0.4 hurt (-0.29%/month, t -2.1). Lowering the required lead tests whether the current 0.2 is delaying good swaps."}
```