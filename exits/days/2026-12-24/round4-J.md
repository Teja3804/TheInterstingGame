I attack **Member D’s conclusion** that the real issue is stop-ATR tightness: “stop-ATR orders are too tight, causing early stop-outs that lock in deep losses.”

The numbers do not support that:

- Widening `stop_atr` does not improve: X010 (`stop_atr=4`) is −0.02/month, t −0.2; X012 (`4.5`) is −0.04/month, t −0.4; X015 (`5`) is −0.05/month, t −0.4. All are roughly flat or slightly worse than current.
- Stop-reached trades do **not** “keep falling” after exit: drift is +0.24 at 1d, +0.19 at 3d, +0.08 at 5d, then −0.25 at 10d (t −0.6) and −0.33 at 20d (t −0.5). The later negative is small and not persistent.
- Replacement underperformance for stop-reached is not sustained: −0.30 at 5d (t −0.8), +0.04 at 10d, −0.07 at 20d.
- Stop-reached average exit from entry is −9.15%, but that is an outlier bucket; most exit buckets have positive post-exit drift at 1d/3d/5d.

What these results teach about why exits go wrong: exits are generally **early, not late**. Most buckets — every exit, left ranking, loss limit/contract end, rank faded, sold at profit — show positive drift after exit, and since 2024 the drift is stronger. Sold-at-loss recovery is weak, and stop-reached later drift is noise. So the data do not support the proposed stop widening or `loser_slack=0.2`; they suggest exits cut off continuing winners more than they lock in deep losses.

Proposed new rules, using the least explored settings:

```json
{"rule": {"target_r": 1.0}, "why": "Most exit buckets have positive post-exit drift, so forcing a profit target before closing would prevent exits that cut off winners."}
```

```json
{"rule": {"unranked": 2}, "why": "Left-ranking and rank-faded exits show positive drift; requiring two consecutive unranked evenings before closing would avoid exits while rank information is absent."}
```