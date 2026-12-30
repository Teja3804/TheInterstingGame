**Attack on Member G's weakest conclusion**  
Member G argues for `stop_atr: 2.5` (“3 ATR gives too much room; cutting at 2.5 ATR preserves capital on names that never work”). The numbers contradict this directly. The *stop-reached* bucket (616 trades) peaks at only **+1.62 %** before closing at **−9.16 %** and continues falling **−0.47 % at 20d** (t=−0.8). These are not good trades stopped prematurely—they are structurally broken trades that never work. Tightening the stop to 2.5 ATR would merely exit the same broken trades *earlier* (at smaller losses), increasing the stop-reached count without improving trade quality. Meanwhile, today’s only non‑negative test is **X049** (`max_hold=21, stop_atr=3.5`: +0.01 %/month, t=+0.1), which *widens* the stop—direct evidence that the “too much room” hypothesis is wrong. The real leak is the **“loss limit or contract end”** bucket (1,597 trades): they exit with a +1.39 % average profit after a −3.52 % drawdown, then the stock mean‑reverts **+0.84 % at 20d (t=2.5)** while the replacement captures only **+0.19 %**. This is a risk‑limit exit problem, not a stop-distance problem.

**What the results teach about WHY exits go wrong**  
1. **Two distinct non‑rank leaks** drive the underperformance:  
   - *Risk-limit exits* (“loss limit or contract end”, 1,597 trades) cut trades at local extremes that mean‑revert **+0.84 % over 20 sessions**; replacements recoup only **+0.19 %**.  
   - *Time-limit exits* (“time limit”, 168 trades) cut winners at **+5.45 %** that drift **+0.86 % further**; replacements *underperform* **−0.12 % at 20d**.  
2. **Rank-fade exits (66 % of total) work as designed**: replacement beats sold stock by **+0.41 % at 20d**.  
3. **Since 2024, post-exit drift has widened systematically** to **+0.75 % at 20d (t=3.3)** across *all* exit types—a regime shift confirming the holding window is now too short.  
4. **Single-parameter tweaks are exhausted** (best +0.07 %/month, t≤1.2) because each addresses only one leak; the regime shift demands simultaneous extension of *both* risk and time boundaries.  
5. **“Left the ranking” (222 trades)** shows the same pattern: **+1.32 % rebound at 20d** but replacement fails at 20d (**−0.08 %**). The `unranked` grace period (currently 1 evening) is the least explored setting and directly governs this bucket.

```json
{"rule": {"unranked": 3}, "why": "\"Left the ranking\" exits (222 trades) show +1.32% mean-reversion at 20d while the replacement underperforms (-0.08%). Current unranked=1 forces exit after one unranked evening; extending to 3 evenings captures this drift without affecting rank-fade logic, attacking a third non-rank leak bucket that is completely unexplored."}
```

```json
{"rule": {"max_hold": 21, "unranked": 3}, "why": "Combines the one-session time-limit extension (addressing the +0.86% post-exit drift on time-limit exits) with a 3-session unranked grace period (addressing the +1.32% rebound on unranked exits). Since 2024 the post-exit drift widened to +0.75% at 20d (t=3.3) across all types, confirming the regime demands simultaneous extension of both time and risk boundaries; this combo attacks the two largest non-rank leaks (time-limit and unranked) together."}
```