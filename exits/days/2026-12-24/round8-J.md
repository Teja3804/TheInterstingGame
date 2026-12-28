I attack Member D’s weakest conclusion: that stop-reached trades keep falling after exit, the replacement underperforms, and sold-at-loss trades stay loss-making.

- Stop-reached (616): post-exit drift is +0.24% (1d), +0.19% (3d), +0.08% (5d); only 10d (-0.25%, t=-0.6) and 20d (-0.33%, t=-0.5) turn negative, which is noise. Replacement minus sold is -0.30% (5d, t=-0.8), +0.04% (10d), -0.07% (20d): no sustained underperformance.
- Sold-at-loss (3471): drift is +0.10% (1d), +0.04% (3d), +0.03% (5d), -0.02% (10d), +0.03% (15d), +0.18% (20d); it recovers weakly, not stays loss-making.
- Direct tests: X010 `stop_atr=4`: -0.02%/month, t=-0.2; X012 `stop_atr=4.5`: -0.04%/month, t=-0.4; X015 `stop_atr=5`: -0.05%/month, t=-0.4. X014 `loser_slack=0.2`: -0.35%/month, t=-2.6. Widening stop and adding loser slack do not help.

What this teaches: The dominant exit is rank faded (5015/7613 = 65.9%). For rank faded, the sold stock is essentially flat (+0.01%, -0.01%, +0.01% at 1/3/5d), while the replacement beats the sold stock by +0.35% (5d, t=+4.6), +0.43% (10d, t=+4.2), +0.44% (20d, t=+3.5). So the rank-faded exit is doing its job: the replacement outperforms. Stop and loss exits show no persistent underperformance. The tested single-rule changes are flat/worse, so the current rule is close to a local optimum.

No new rules are justified; the results say nothing left to gain. I propose none.