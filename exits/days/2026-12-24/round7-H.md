**Weakest conclusion to attack: Member J’s.**  
J argues that exits are “premature” because of rank/confirm/swap timing, cutting off stocks that keep moving, and implies those rules should be loosened.

That conclusion fails on three counts:

1. **The dominant exit is not stranding a winner.** “Rank faded” is 5 015 of 7 613 exits (65.9%). After those exits the sold stock is essentially flat: +0.01 % / −0.01 % / +0.01 % at 1/3/5d (t = 0.3 / −0.2 / 0.2). Meanwhile the replacement beats the sold stock by +0.35 % / +0.43 % / +0.44 % at 5/10/20d (t = 4.6 / 4.2 / 3.5). The sold name goes sideways; the replacement trends. That is exactly what a good exit should look like, not a mistake.

2. **Positive post-exit drift is universal, not diagnostic.** Every exit bucket drifts positive after exit (every exit +0.13 % at 1d; sold at profit +0.16 %; even sold at loss +0.10 %). Since 2024 the drift is higher (+0.24 % / +0.28 % / +0.27 % at 1/3/5d), but the replacement edge is still +0.33 % / +0.35 % / +0.32 %. A sold stock rising is not proof of a bad exit (rule 3); what matters is whether the replacement does better, and it does.

3. **Every direct loosening test loses.** confirm=2 is −0.48 %/month (t −2.2); swap_lead=0.4 is −0.29 (t −2.1); keep_rank=0.7 is −0.15 (t −1.0); winner_slack=0.2 is −0.36 (t −2.0); loser_slack=0.2 is −0.35 (t −2.6); max_hold=10 is −0.25 (t −1.8). If premature exits were the problem, relaxing rank/confirm/swap/hold rules should help. It does not.

**What these results teach about WHY exits go wrong**

- Exits do **not** go wrong because stops are too tight. Widening stop_atr to 4 / 4.5 / 5 is flat or worse (−0.02 / −0.04 / −0.05 %/month, t ≈ −0.2 to −0.4). Stop-reached trades do not keep falling after exit (+0.24 / +0.19 / +0.08 % at 1/3/5d; later negatives are noise, t ≈ −0.6 to −0.5), and replacements do not persistently underperform (−0.30 % at 5d, t −0.8, then flat).
- Exits do **not** go wrong because losers are cut too fast. Sold-at-loss recovery is weak (+0.10 % at 1d, +0.18 % at 20d, t = 0.7), and giving losers slack (loser_slack=0.2) degrades performance by −0.35 %/month (t −2.6).
- Exits do **not** go wrong because winners are cut too early in a way that matters. Rank-faded names go sideways after exit; the replacement captures the drift. The positive post-exit drift appears in *every* bucket, so it is not evidence of exit error—it is likely general post-entry drift that the replacement harvests more effectively.
- The real lesson: the current exit rule sits close to a local optimum. With 79 rules already tested, further loosening or tightening of keep_rank, winner_slack, loser_slack, confirm, swap_lead, max_hold, stop_atr, or target_r is more likely to overfit past noise than to find a durable edge. The exit desk is not the weak link.

**New rules:** None. The results say there is nothing left to gain from exit-parameter tweaks; proposing another rule now would be data mining on the same years.