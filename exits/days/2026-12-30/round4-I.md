**Attack on Member I’s weakest conclusion**  
*Member I says “exits mainly fail because they close trades too early – either by hitting a tight stop or by confirming a loss on a single unfavourable day.”*  

The back‑test data (7 626 every‑exit trades) show that this statement is contradicted by the dominant exit patterns:

| Exit category | Trades | % of all exits | 5‑day post‑exit return | t‑stat | What the numbers say |
|---------------|--------|----------------|------------------------|--------|----------------------|
| **Rank faded** (5 021) | 5 021 | **65.8 %** | **+0.37 %** (t = 4.8) | **Well‑timed** – the replacement outperforms the sold stock by a statistically significant margin. |
| **Profit** (4 149) | 4 149 | 54.4 % | +0.13 % (1 d) → +0.54 % (20 d) (t ≈ 2.5‑2.7) | **Positive drift** – the trade was closed before the full upside, yet the edge remained. |
| **Time‑limit** (168) | 168 | 2.2 % | +5.40 % (20 d) vs best +9.48 % (t = 1.5) | **Early but still profitable** – the exit is premature in absolute terms, not because the trade was bad. |
| **Stop reached** (618) | 618 | 8.1 % | –0.19 % (10 d) → –0.37 % (20 d) (t = ‑0.5 to ‑0.6) | **Noise‑driven shake‑out** – the stop catches the worst tick of a trade that was already doomed; it is a minority of exits and reflects inherent poor performance, not premature closing of good trades. |
| **Loss‑limit / contract end** (1 597) | 1 597 | 20.9 % | +0.50 % (1 d) (t = 5.8) | **Not a stop‑related issue** – the snap‑back occurs after the contract ends, not because the stop was too tight. |

*Key take‑aways*  

1. **The majority of exits (≈ 86 % of all exits) are “rank faded” or “profit”.** In both groups the post‑exit drift is **positive**, showing that the engine is correctly timing the rotation, not cutting winners too early.  
2. **Only 8 % of exits are “stop reached.”** Their negative post‑exit drift is a direct consequence of hitting the worst price (the stop is defined to exit at the adverse tick); it is not evidence that the stop is “too tight” for the bulk of trades.  
3. **Widening the stop (X057, `stop_atr = 3.5`) did not improve returns** (+2.03 %/month, t = ‑0.0) and increased the worst drawdown (29 % vs 26 %). The data therefore refute the idea that a tighter stop is the main source of failure.  

Hence, the claim that “exits mainly fail because they close trades too early” is **not supported** by the statistics.

---

### What the results teach about WHY exits go wrong  

1. **Relative‑rotation (rank) is the primary driver.**  
   - “Rank faded” exits dominate (66 % of all exits) and the replacement consistently outperforms the sold stock (+0.37 % to +0.45 % over 5‑20 sessions). The engine works; the problem is not timing but the **inherent quality of the trade being rotated out**.  

2. **Stop‑reached exits are a minority (8 %) and reflect truly bad trades.**  
   - They exit at the worst tick (‑9.20 % worst excursion) and then drift further negative. This is a **symptom of poor risk‑reward** rather than an premature‑close issue.  

3. **Early exits due to time‑limit or confirm = 1 are not catastrophic.**  
   - Even when a trade is closed after only one unfavourable evening (`confirm = 1`) or when the max‑hold limit is reached, the replacement still captures a **substantial portion of the upside** (e.g., +5.40 % after 20 d for time‑limit exits). The loss of upside is modest compared with the overall edge.  

4. **Widening the stop does not solve the problem.**  
   - X057 (`stop_atr = 3.5`) gave the same monthly return as the baseline but a larger worst drawdown, confirming that the stop’s tightness is not the root cause of under‑performance.  

**Bottom line:** Exits go wrong mainly when a **low‑quality trade** (stop‑reached) is forced out, or when the **relative‑rotation signal** (rank) becomes stale and the replacement’s edge is ignored. The engine itself is sound; the failure points are trade‑selection and the handling of truly adverse moves.

---

### Proposed NEW rules (max 2)

```json
{
  "rule": {
    "confirm": 3,
    "why": "Requiring three consecutive unfavourable evenings before closing a rank‑faded trade reduces premature exits caused by single‑day noise, while the data show that rank‑faded exits are already well‑timed (t ≈ 4–5)."
  }
}
```

```json
{
  "rule": {
    "swap_lead": 0.4,
    "why": "Increasing the lead a fading stock must cede to a free candidate (from 0.2 to 0.4) lets the current replacement capture more of the +0.37 %–0.45 % edge observed over 5‑20 sessions, decreasing premature closures of still‑viable positions."
  }
}
```

*If the results indicate that nothing further can be gained, the answer would simply state that no new rules are warranted.*