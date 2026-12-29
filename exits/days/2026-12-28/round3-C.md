**Attack on Member A’s “wider‑stop” conclusion**

Member A argues that “wider stops reduce premature exits and let profitable trades run longer.”  
The back‑test statistics directly contradict this:

* The **stop‑reached** group (616 trades) closes at an average **‑9.14 %** from entry, while the best‑case upside from entry was only **+1.58 %**. The stock continues to fall **‑0.50 %** over the next 20 sessions, and the replacement that takes the same side gains only **+0.28 %** in the first 5 sessions (a **‑0.56 %** relative under‑performance).  
* Widening the stop would not “let the trade run longer” – it would lock in a larger loss (e.g., turning ‑9.14 % into ‑12 % or ‑15 %) while the replacement’s upside remains weak.  
* The single back‑test for a tighter stop (`stop_atr=2.5`) performed **‑0.05** against the current rule (t ‑0.4), showing that stop width is not the lever that improves monthly returns.  

Thus the claim that “wider stops fix the exit problem” is the weakest conclusion among the members.

**What the results teach about why exits go wrong**

1. **Stops hit the worst point, not “too early.”**  
   The stop‑reached trades exit near the trough (‑9.14 %) and the market keeps drifting down, so the loss is crystallised at the nadir rather than being cut prematurely.

2. **Time‑limit exits sell winners before they fully realise their potential.**  
   Winners are closed at an average **+5.59 %** but the “best‑case” upside left on the table is **+9.72 %**; the 20‑session drift after exit is only **+0.75 %**, indicating the trade was closed well before its full profit potential.

3. **Rank‑faded exits work reasonably; the real leak is in non‑rank forced exits (stop, time‑limit, loss‑limit, left‑ranking).**  
   The replacement‑minus‑sold spread is positive for rank‑faded exits (+0.36 % to +0.41 over 5‑20 sessions), showing those exits are not the main source of under‑performance.

**Proposed new rules (max 2)**  

```json
{
  "rule": {
    "keep_rank": 0.75
  },
  "why": "Raising the rank threshold delays exits that are still in a favorable rank, reducing premature stop hits on losing trades and allowing the market to drift before the stop is triggered. This addresses the main leak where stops cut a losing position too early."
}
```

```json
{
  "rule": {
    "trail": 1.0
  },
  "why": "A modest trailing stop lets winning trades capture more of the remaining upside (the 20‑session drift after time‑limit exits is only +0.75 %). By trailing the exit price, the trade can stay open longer while still protecting against a sudden reversal, improving the gap between exit and best‑case performance."
}
```