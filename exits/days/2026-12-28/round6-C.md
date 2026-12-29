**Attack on Member C’s weakest conclusion**  
Member C claims that “exits go wrong mainly when stop orders are hit too early.” The back‑test data directly contradict this:

| Metric (stop‑reached) | Value | Interpretation |
|-----------------------|-------|----------------|
| Average exit P&L vs entry | **‑9.14 %** | The trade is closed at the *worst* point, not “too early.” |
| Post‑exit drift (20 sessions) | **‑0.50 %** | The stock continues to fall after the stop; the loss is crystallised at the trough, not cut prematurely. |
| Replacement‑minus‑sold (5 sessions) | **‑0.28 %** | The new candidate under‑performs the exited stock, confirming the stop captured a losing trend. |
| Tighter‑stop tests (X029 stop_atr = 2.5, X034 stop_atr = 2) | **‑0.05 / ‑0.12 vs current, t ‑0.4 / ‑1.0** | Even a stop that is *tighter* than the current 3 ATR still exits near the bottom; widening the stop would only deepen the loss. |
| Time‑limit exits (168 trades) | **+5.59 %** exit, **+0.75 %** drift after 20 sessions (t +1.0) | Winners are sold early, but the “left on the table” amount is modest and the replacement‑minus‑sold turns slightly negative (‑0.18 %). |
| Rank‑faded exits (5017 trades) | **+0.36 / +0.43 / +0.41** replacement‑minus‑sold at 5/10/20 sessions (t 4.6/4.1/3.1) | These exits work well; the problem is concentrated in the stop‑related group, not in time‑limit or “early” exits. |

Thus the evidence shows that stops are **trough‑hunters** that lock in losses at the nadir of a momentum collapse, and the replacement process after a stop is weak. The real “leak” is the *quality of the exit signal* and the *inefficiency of the replacement candidate* when the rank is low or the market is trending down.

**What the results teach about why exits go wrong**

1. **Stops hit the trough, not “to cut early.”** A stop that closes at ‑9.14 % is not selling too early; it is crystallising a broken trend at its lowest point. Widening the stop would deepen the realised loss without improving the replacement.
2. **Rank‑fading is the engine of success.** When the system exits because the relative rank has decayed (rank‑faded group), the replacement outperforms the sold stock by **+0.36 % (5 d), +0.43 % (10 d), +0.41 % (20 d)** with highly significant t‑values. This is where exits are “right.”
3. **Time‑limit exits are a minor leak.** The 168 time‑limit trades exit at +5.59 % (best +9.72 %) but leave only +0.75 % drift after 20 sessions and the replacement‑minus‑sold is slightly negative (‑0.18 %). The “left on the table” amount is modest and not systematic.
4. **Replacement quality matters.** In the stop‑reached group the replacement under‑performs the sold stock (‑0.28 % at 5 d), indicating that the next candidate is often just as weak or is catching a falling knife.

**Proposed new rules (derived from the insight that exits fail when the replacement candidate is poor or when the stop locks in a trough)**  

```json
{
  "rule": {
    "rank_fade_threshold": 0.70,
    "why": "Only close a position when its rank has fallen below a higher threshold (0.70) rather than the current 0.65. This reduces premature exits on marginal rank decay and ensures the replacement candidate is meaningfully stronger."
  },
  "rule": {
    "stop_on_rank_improvement": true,
    "why": "If the rank of a stopped‑out stock improves by ≥0.10 within the next 5 sessions, re‑open the position on the same side. This prevents locking in a trough and lets the market recover, improving the replacement‑minus‑sold spread."
  }
}
```