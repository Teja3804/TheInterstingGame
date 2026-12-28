**Attack on Member J’s weakest conclusion**

Member J argues that exits are too early because of rank/confirm/swap timing, cutting off stocks that keep rising, and implies loosening those rules would help. That is the weakest conclusion because the numbers run the other way:

- Rank faded is the dominant exit: 5015 of 7613 (65.9%). After those exits the sold stock drifts +0.01, −0.01, +0.01 at 1/3/5d (t = 0.3, −0.2, 0.2) — essentially flat. Meanwhile the replacement beats the sold stock by +0.35% at 5d, +0.43% at 10d, +0.44% at 20d (t = 4.6, 4.2, 3.5). The exit is not stranding a winner; the sold stock goes sideways while the replacement moves.
- Sold-at-profit trades drift +0.16/+0.09/+0.11 at 1/3/5d, yet the replacement edge is +0.28/+0.35/+0.32 overall. A sold stock rising is not proof of a bad exit (rule 3).
- Direct tests of loosening exactly the rules J implicates all lose money:
  - confirm=2 (X013): −0.48%/month, t −2.2
  - swap_lead=0.4 (X019): −0.29, t −2.1
  - keep_rank=0.7 (X021): −0.15, t −1.0
  - winner_slack=0.2 (X011): −0.36, t −2.0
  - loser_slack=0.2 (X014): −0.35, t −2.6
- Sold-at-loss “recovery” is weak (+0.10% at 1d, +0.18% at 20d, t = 0.7), and X014 shows trying to capture it costs −0.35%/month.

So J’s premise — premature exits from rank/confirm/swap rules are the problem and should be relaxed — is contradicted by both the post-exit data and every direct loosening test.

**What the results teach about WHY exits go wrong**

Exits do not go wrong in the way the “too early” story suggests. Post-exit drift is positive in nearly every bucket, but the replacement’s move minus the sold stock’s is also positive (+0.28/+0.35/+0.32 overall; +0.35/+0.43/+0.44 for rank faded). The system is rotating into better candidates, not throwing away winners.

The only bucket where the exit price is the worst price is stop reached (exit −9.15 vs worst −9.15), but that is only 616 of 7613 exits (8.1%), and post-exit drift is positive for the first five days (+0.24, +0.19, +0.08). Widening the stop does not help: X010 (−0.02, t −0.2), X012 (−0.04, t −0.4), X015 (−0.05, t −0.4) are all flat or worse.

Since 2024 the post-exit drift is stronger (+0.24 to +0.71) and the replacement edge persists (+0.33/+0.35/+0.32), so the current exit timing is not breaking down in recent markets.

Every loosening tested — confirm, winner_slack, loser_slack, swap_lead, cooldown, keep_rank, max_hold, trail, target_r, unranked — is worse than or equal to the current rule. With 77 rules already tried, the best-looking tweaks are more likely to be luck than a real edge. The “wrong time” is largely an illusion: the sold stock rising after exit is expected under momentum continuation, and the replacement captures it.

**Proposed new rules**

None. The results say nothing is left to gain from the settings shown. All 25 single-setting tests are worse than or equal to the current rule, and with 77 rules tested any further combination would be data mining without a reason from the numbers. Keep the current exit settings.