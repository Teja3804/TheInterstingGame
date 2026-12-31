**Attack on weakest conclusion**  
Member I proposes three changes: `stop_atr: 3.5`, `keep_rank: 0.75`, `confirm: 3`. All three are contradicted by the numbers.

- **`stop_atr: 3.5`** – X057 tested exactly this: +2.03%/month, **t = −0.0** vs current, worst fall **29% vs 26%**. A wider stop did not reduce shake-outs; it added drawdown with zero return benefit. The “stop reached” bucket (618 trades) exits at the worst tick (−9.20%) and the stock then drifts *further against* the original position (−0.19% at 10d, −0.37% at 20d). The stop is not exiting “too early”; it is exiting bad trades that keep getting worse.

- **`keep_rank: 0.75`** – A higher `keep_rank` closes longs **sooner** (rank < 0.75 vs 0.65), the opposite of “delays closing”. It would increase turnover on the 66% of exits (“rank faded”) that already show a strong, persistent replacement edge (+0.37% at 5d, +0.45% at 10d, t = 4.8/4.4).

- **`confirm: 3`** – Would require three consecutive unfavourable evenings before a rank-faded exit. The current `confirm = 1` produces well-timed rotations: the replacement beats the sold stock by +0.37–0.45% over 5–10 sessions (t = 3–4.8). Slowing this engine down without evidence that single-day noise is harmful is a solution in search of a problem.

---

**What the results teach about WHY exits go wrong**

1. **The desk is a relative-rotation engine, not an absolute-timing engine.**  
   “Rank faded” (5,021 trades, 66%) is the dominant exit. The sold stock drifts flat/negative (−0.02% to +0.31%) while the replacement earns +0.37–0.45% over 5–10 sessions (t = 3–4.8). The exit is *right* because it rotates from weaker to stronger candidates; absolute post-exit drift is irrelevant.

2. **Hard stops exit bad trades, not good trades shaken out by noise.**  
   “Stop reached” trades never worked (best excursion +1.58%, worst −9.20%). The stop catches the maximum adverse excursion *by definition*, and the stock continues against the position after 5 days. Widening the stop (X057) only let the loss run deeper (worst fall 29% vs 26%) with no return improvement.

3. **Forced exits (contract end / loss limit) show an absolute rebound but a relative edge for the replacement.**  
   “Loss limit or contract end” (1,597 trades) snaps back +0.50% next day (t = 5.8), yet the replacement still wins +0.14–0.31% over 5–20 sessions. This is the cost of rolling futures, not a flaw in the exit logic.

4. **Profit and time-limit exits leave absolute gains on the table, but every tested extension failed because the model’s edge decays with hold time.**  
   Time-limit exits capture +5.40% vs a best of +9.48%; profit exits capture +4.20% vs +6.14%. The replacement edge for “rank faded” persists to 10 sessions then fades (+0.40% at 20d, t = 3.0), confirming that the model’s horizon is short.

5. **Since 2024, all exit types show positive post-exit drift (+0.20 to +0.70%, t = 1.7–3.1).**  
   This signals a regime shift or model improvement, not a systematic exit error. The rotation logic still holds: replacements beat sold stocks.

---

**New rules**  
The least explored settings are `confirm` and `unranked`. The data suggests `confirm = 1` works well for the core rotation, but a tiny increase may filter single-day noise on marginal rank crosses without materially delaying the strong replacement edge. `unranked = 1` forces an exit after one session without a rank; “left the ranking” exits (222 trades) show the sold stock rising +1.34% at 20d while the replacement edge decays to +0.02% – a longer grace period may avoid forced exits on temporary data gaps.

```json
{"rule": {"confirm": 2}, "why": "Rank-faded exits (66% of total) show a strong replacement edge at 5-10 sessions (+0.37-0.45%, t=3-4.8). A 2-day confirm filters single-day noise on marginal rank crosses while the edge persists long enough to absorb a one-session delay. Tests confirm=1 vs 2 directly; no other parameter changed."}
```

```json
{"rule": {"unranked": 3}, "why": "Left-the-ranking exits (222 trades) show the sold stock rising +1.34% at 20d and replacement edge fading to +0.02%. A 3-session grace period allows temporary data gaps to resolve or the stock to re-enter the ranking, avoiding forced exits that look mistimed in absolute terms and offer no relative benefit."}
```