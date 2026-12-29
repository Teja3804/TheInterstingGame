**Attack on Member C’s weakest conclusion**

Member C claims that “exits go wrong mainly when stop orders are hit too early.”  
The back‑test statistics show the opposite:

| Metric | Value (stop‑reached) | Interpretation |
|--------|---------------------|----------------|
| **Exit P&L vs entry** | **‑9.14 %** (average) | The trade is closed at the *worst* point, not “too early.” |
| **Post‑exit drift (20 sessions)** | **‑0.50 %** | The stock keeps falling after the stop; the loss is crystallised at the trough, not cut prematurely. |
| **Replacement‑minus‑sold (5 sessions)** | **‑0.28 %** | The new candidate on the same side under‑performs the exited stock, confirming the stop captured a losing trend rather than a premature exit. |
| **Tighter‑stop test (X029, stop_atr = 2.5)** | **‑0.05 vs current, t ‑0.4** | Even a stop that is *tighter* than the current 3.0 ATR does not improve the outcome; it still exits near the bottom and the after‑exit drift remains negative. |
| **Time‑limit exits** | **+5.59 %** exit, **+0.75 %** drift after 20 sessions | Winners are sold early, but the loss‑side evidence (stop‑reached) dominates the “exit problem.” |

Thus the data refute C’s premise: stops are not cutting winners too soon; they are cutting *losers* at their nadir, and widening the stop would only deepen the loss without giving the replacement a chance to recover.

**What the results teach about why exits go wrong**

1. **Stops hit the worst point, not “too early.”**  
   The stop‑reached group exits at ‑9.14 % while the best‑case upside from entry was only +1.58 %. The market continues down (‑0.50 % over the next 20 sessions), so the loss is locked in at the trough.

2. **Time‑limit exits sell winners before they fully realise their potential.**  
   Winners are closed at an average +5.59 % but the “best‑case” upside left on the table is +9.72 %; the post‑exit drift (+0.75 % at 20 sessions) is modest, indicating that the rule truncates the profit curve.

3. **Rank‑based exits work well.**  
   Rank‑faded trades (5017) show strong replacement‑minus‑sold spreads (+0.36 % to +0.41 % over 5‑20 sessions) while the sold stock drifts only +0.30 % over the same horizon.

4. **The main leak is the stop‑reached category**, where the combination of a fixed ATR‑based stop and a long holding period lets losing trends run to their bottom before the stop fires.

**Proposed new rules (derived from the insight that stops should adapt to rank deterioration and avoid holding losing positions too long)**

```json
{
  "rule": {
    "keep_rank": 0.65,
    "dynamic_stop_atr": 3.5,
    "why": "If a position's rank falls below keep_rank + 0.1, the stop distance is tightened to 3.5 ATR (instead of the base 3.0) to exit sooner when the underlying trend weakens, preventing the stop from being hit at the trough."
}
```

```json
{
  "rule": {
    "max_hold_loss": 12,
    "forced_close_pct": 2.0,
    "why": "If a losing trade has been open for more than 12 sessions, close it at 2 × stop_atr (i.e., 6 ATR) regardless of rank, to avoid prolonged exposure to a deteriorating position."
}
```

These rules address the two root causes identified:

* **Adapt the stop to rank decay** – a tighter stop when rank deteriorates reduces the chance that the stop is hit at the worst price.
* **Limit the lifespan of losing trades** – a forced close after a fixed number of sessions or a fixed loss‑percentage prevents the trade from lingering until the market reaches its nadir.