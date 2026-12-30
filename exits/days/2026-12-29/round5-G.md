**Attack on Member F**

Member F’s weakest claim is that exits are “closed too early” — by stop‑losses before recovery, or by rank/time rules before a rebound — and that `max_hold=21` plus `target_r=1.5` fixes the root cause. The numbers contradict this at every point:

- **Stop‑reached (616 trades):** peaked at only **+1.62%**, closed at **−9.16%** (the trade’s worst point), and kept falling **−0.47% at 20d** (t −0.8). These were not stopped too early; they were stopped at the bottom of names that never recovered. Widening the stop was already tested: X049 (`stop_atr=3.5`) was **+0.01%/month, t +0.1** — flat. Stop distance is not the lever.
- **Longer hold was tested and failed:** X048 (`max_hold=21, target_r=1.5`) **−0.11%/mo, t −1.1**; X047 (`max_hold=21, cooldown=5`) **−0.17%/mo, t −1.7**; X051 (`max_hold=21, unranked=3`) **−0.13%/mo, t −1.3**. None beats the current rule (+2.32%/mo since 2024).
- **Time limit (168 trades):** closes at **+5.45% profit**, yet the replacement underperforms the sold stock by **−0.12 at 20d**. Holding would not have meaningfully helped, and this bucket is only ~2% of exits.
- **Loss limit / contract end (1,597 trades):** closes at **+1.39% profit**, not a locked‑in loss. The post‑exit drift (+0.84 at 20d) is only partly matched by the replacement (+0.19 at 20d). That is a replacement‑quality gap, not an exit‑timing error.
- **Sold at a profit:** F’s “+1.08% if held” arithmetic double‑counts the same drift. The table gives no replacement‑minus‑sold for this bucket; the all‑swap figure is **+0.34 at 20d**, not +0.54.

**What the results teach about WHY exits go wrong**

Exits are not mainly too early.

1. **Rank faded is the dominant, working exit:** 5,018 of 7,621 exits. These close at **+1.22%** after a **−2.78%** drawdown, and the replacement beats the sold stock by **+0.41% at 20d (t 3.0)**. The engine is rotating out of fading names into better candidates — that is the exit doing its job.
2. **Stops exit broken trades, not premature winners:** stop‑reached trades peaked at +1.62%, exited at −9.16%, and kept drifting down. The problem is not the stop; it is that these names are structurally weak and the replacement edge is thin (+0.23 at 20d, t 0.6).
3. **Mechanical non‑rank exits close in profit:** loss limit/contract end exits at +1.39%, time limit at +5.45%. The post‑exit drift is real but small, and the replacement captures little of it (+0.19 and −0.12 at 20d). Contract end is forced by futures expiry and cannot be tuned. The residual gap is replacement quality, not exit timing.
4. **Every tested parameter change has underperformed or been flat:** cooldown, max_hold, target_r, stop_atr, swap_lead, unranked, loser_slack, winner_slack — all worse or equal to the current rule. With 105 rules tried, the post‑exit drift (+0.39% at 20d for every exit, t 2.4) has not been turned into a reliable rule improvement.
5. **A sold stock rising after exit is not proof of a bad exit:** for rank faded and stop‑reached, the replacement outperforms; for time limit it does not. The exit must be judged against the replacement, not against the sold stock in isolation.

**Proposed new rules**

None. The results do not support a new exit rule. Every modification tested so far has lost to or matched the current rule, and the least‑explored settings (confirm, unranked, trail) have no backing numbers to justify a specific value. Further tinkering risks fitting luck among 105 tried rules. The current exit engine should be left unchanged.