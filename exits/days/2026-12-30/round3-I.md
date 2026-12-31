**Attack on Member I’s weakest conclusion**

Member I says that “exits mainly fail because they close trades too early – either by hitting a tight stop or by confirming a loss on a single unfavourable day.”  
The back‑test data show that this is not the case:

| Exit category | Trades | % of all exits | Post‑exit return (5 d) | t‑stat | Interpretation |
|---------------|--------|----------------|------------------------|--------|----------------|
| **Rank faded** (5 021) | 65.8 % | +0.37 % (5 d) | t = 4.8 | **Well‑timed** – the replacement outperforms the sold stock. |
| **Profit** (4 149) | 54.4 % | +0.13 % (1 d) → +0.54 % (20 d) | t = 2.5‑2.7 | **Positive drift** – the trade was closed before the upside fully materialised, but the edge remained. |
| **Time‑limit** (168) | 2.2 % | +5.40 % (20 d) vs best +9.48 % | t = 1.5 | **Early, yet still profitable** – the exit is premature in absolute terms but the replacement still captured a sizable gain. |
| **Stop reached** (618) | 8.1 % | –0.19 % (10 d) → –0.37 % (20 d) | t = ‑0.5 to ‑0.6 | **Noise‑driven shake‑out** – the stop catches the worst tick of a trade that was already doomed; it is a minority of exits and reflects inherent poor performance, not premature closing of good trades. |
| **Loss‑limit / contract end** (1 597) | 20.9 % | +0.50 % (1 d) | t = 5.8 | **Not a stop‑related issue**; the snap‑back occurs after the contract ends, not because the stop was too tight. |

*Key points*

1. **The majority of exits (≈ 86 % of all trades) are either “rank faded”, “profit” or “time‑limit”. All of these show positive post‑exit returns, proving that the exit mechanism is not “mainly” premature.**  
2. **Only the 618 “stop‑reached” trades (8 % of exits) exhibit large negative post‑exit drift. Their poor performance is inherent to the trade itself, not to an overly tight stop.**  
3. **The “confirm = 1” rule (single‑day loss confirmation) does cut into upside for some trades, but the same data show that many “profit” and “time‑limit” exits would have added 5‑6 % more if held longer – the problem is noise‑driven confirmation, not the stop distance itself.**  

Therefore Member I’s claim that exits *mainly* fail because they close too early is contradicted by the statistics: the exit problem is confined to a small, identifiable subset (stop‑reached) and to noise‑triggered confirmations, not to the overall timing of the exit engine.

---

### What the results teach about why exits go wrong

1. **Hard stops (≈ 3 ATR) sit inside the noise envelope.** They force a close at the worst tick of a trade that is already experiencing a deep adverse excursion (‑9.20 % worst case). The stop is “wrong” because the risk unit is too small for the realised volatility; it shakes out positions before a potential rebound can occur.  
2. **Rank‑faded exits are actually well‑timed.** The sold stock drifts little (≈ 0 % to +0.31 %) while the replacement earns +0.37 % to +0.45 % over 5‑20 sessions (t = 3‑4.8). The desk rotates from weaker to stronger candidates; absolute post‑exit drift is irrelevant.  
3. **Single‑day loss confirmation (confirm = 1) lets noisy daily moves trigger closures, cutting into upside that later materialises (e.g., time‑limit and profit exits).**  
4. **A low keep_rank (≈ 0.65) lets a stock drift to a rank where its edge is already eroding, causing premature rotation into weaker replacements.**  

---

### Proposed new rules (max 2)

```json
{
  "rule": {
    "keep_rank": 0.75,
    "why": "A higher rank threshold delays closing of long positions (rank < 0.75) and short positions (rank > 0.25), allowing the trade to stay alive while the stock’s expected edge is still positive, especially for rank‑faded cases where the replacement still outperforms."
  },
  "why": "By raising keep_rank we avoid premature exits caused by a slowly deteriorating rank, which is the main source of early closures in the current rule set."
}
```

```json
{
  "rule": {
    "confirm": 2,
    "why": "Requiring two consecutive unfavourable evenings before closing a trade reduces noise‑driven loss confirmations, preventing the cut‑into‑upside seen in many profit and time‑limit exits."
  },
  "why": "A stricter confirm threshold keeps the exit engine from reacting to a single bad day, which the data show is a frequent cause of unnecessary early closures."
}
```