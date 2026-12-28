I attack Member D’s conclusion that the real issue is stop‑ATR tightness: “stop‑ATR orders are too tight, causing early stop‑outs that lock in deep losses.” The numbers do not support it.

- Widening `stop_atr` does not improve: X010 (`stop_atr=4`) is −0.02/month, t −0.2; X012 (`stop_atr=4.5`) is −0.04/month, t −0.4; X015 (`stop_atr=5`) is −0.05/month, t −0.4. All are flat or worse than the current rule.
- Stop‑reached trades do **not** “keep falling” after exit. Drift is +0.24% at 1d, +0.19% at 3d, +0.08% at 5d, then −0.25% at 10d (t −0.6) and −0.33% at 20d (t −0.5). The later negatives are small and statistically indistinguishable from noise.
- Replacement minus sold for stop exits is −0.30% at 5d (t −0.8), +0.04% at 10d, −0.07% at 20d—no sustained underperformance.
- Sold‑at‑loss trades recover weakly: +0.10% at 1d, +0.18% at 20d (t 0.7). X014 (`loser_slack=0.2`) is −0.35/month, t −2.6, worse.

What these results teach about why exits go wrong: most exit buckets (every exit, left ranking, loss limit/contract end, rank faded, sold at profit) show positive post‑exit drift, and the drift is stronger since 2024. This suggests exits cut off continuing winners more than they lock in deep losses. Stop‑reached and sold‑at‑loss later drift is noise. So the problem is not stop tightness or loser slack; it is exit timing relative to rank/confirm/swap rules, causing premature exits of stocks that would have continued to move favorably.

Given that all tested variations (winner_slack=0.2, confirm=2, unranked=2, keep_rank=0.7, trail, max_hold=10, target_r=1, stop_atr changes, loser_slack=0.2, swap_lead=0.4, cooldown) are worse or flat, and no new rule is supported, I propose none.