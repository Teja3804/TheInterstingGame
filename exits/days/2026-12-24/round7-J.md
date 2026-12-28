I attack Member D’s weakest conclusion: that stop-reached trades keep falling after exit, the replacement underperforms, and sold-at-loss trades stay loss-making.

- **Stop-reached (616):** post-exit drift is +0.24% (1d), +0.19% (3d), +0.08% (5d), then -0.25% (10d, t=-0.6) and -0.33% (20d, t=-0.5). Replacement minus sold for stop exits is -0.30% at 5d (t=-0.8), +0.04% at 10d, -0.07% at 20d. No sustained underperformance.
- **Sold-at-loss (3471):** drift is +0.10% (1d), +0.04% (3d), +0.03% (5d), -0.02% (10d), +0.03% (15d), +0.18% (20d). It recovers weakly, not “stays loss-making.”
- **Direct tests:** X010 `stop_atr=4`: -0.02/month, t=-0.2; X012 `stop_atr=4.5`: -0.04/month, t=-0.4; X015 `stop_atr=5`: -0.05/month, t=-0.4. X014 `loser_slack=0.2`: -0.35/month, t=-2.6. All flat/worse.

What this teaches: stop tightness and loser slack are not the core problem. The dominant exit, rank faded (5015/7613 = 65.9%), has essentially flat sold-stock drift, and the replacement beats the sold stock by +0.35% at 5d, +0.43% at 10d, +0.44% at 20d (t +4.6, +4.2, +3.5). A sold stock rising after exit is not proof of a bad exit because the replacement may do better. The tested single-rule changes are flat/worse or 0.00 against current (X023, X027). So no new rule is justified; the current rule is close to a local optimum.

No new rules.