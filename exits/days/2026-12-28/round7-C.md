**Attack on Member A’s weakest conclusion**  
Member A claims that “exits go wrong mainly when stop orders are hit too early.” The back‑test data directly refute this:

* The **stop‑reached** group (616 trades) exits at an average **‑9.14 %** versus entry – the trade is closed at the *worst* point, not “too early.”  
* After the stop the stock continues to fall **‑0.50 %** over the next 20 sessions, confirming the loss is crystallised at the trough, not cut prematurely.  
* The replacement‑minus‑sold spread is **‑0.28 %** after 5 sessions (t ‑0.6) and only **+0.20 %** after 20 sessions, showing the new candidate is weaker, not better.  
* Tighter‑stop experiments (X029 stop_atr = 2.5, X034 stop_atr = 2) are **‑0.05** and **‑0.12** versus the current rule (t ‑0.4 / ‑1.0), i.e., even a stop that is tighter than the current 3 ATR still exits near the bottom; widening the stop would only deepen the realised loss.  

In contrast, the **rank‑faded** exits (5017 trades) show a strong, persistent edge: replacement‑minus‑sold **+0.36 / +0.43 / +0.41** at 5/10/20 sessions (t 4.6/4.1/3.1) while the sold stock drifts only **+0.30 %** over 20 sessions. The system’s real weakness is not the timing of stops but the *quality of the exit signal* and the *inefficiency of the replacement process* when a stock’s rank has collapsed.

**What the results teach about why exits go wrong**  
1. **Stops are “trough‑hunters.”** They lock in losses at the nadir of a momentum collapse; widening the stop does not help – it merely deepens the loss without improving the replacement.  
2. **Rank‑fading is the engine of alpha.** When a stock’s rank decays, swapping it for a fresher candidate yields a consistent positive spread (≈ +0.4 % per 10 sessions).  
3. **Time‑limit and other “early” exits are not systematic leaks.** The tiny time‑limit group (168 trades) exits profitably (+5.59 %) but the forward drift is modest (+0.75 % at 20 sessions) and the replacement edge fades quickly.  

Thus the main problem is **exits that close because the relative strength has already eroded**, not because a stop is triggered “too early.”

**Proposed new rules**

```json
{
  "rule": {
    "keep_rank": 0.75
  },
  "why": "Raise the rank‑threshold for closing a position so that we only exit when the stock’s rank has deteriorated enough to warrant a replacement. This reduces premature closures that lock in losses at the trough and lets the rank‑faded engine work more effectively."
}
```

```json
{
  "rule": {
    "trail": 1.0
  },
  "why": "Introduce a trailing stop that gives back 1 unit of risk from the best close. This lets profitable trades run longer while still protecting against reversals, improving the replacement‑minus‑sold spread and reducing the frequency of stop‑induced trough exits."
}
```