**Attack on Member C’s weakest conclusion**

Member C claims that “exits go wrong mainly when stop orders are hit too early.”  
The back‑test statistics refute this:

| Metric (stop‑reached) | Value | What it tells us |
|-----------------------|-------|-----------------|
| **Exit P&L vs entry** | **‑9.14 %** (average) | The trade is closed at the *worst* point, not “too early.” |
| **Post‑exit drift (20 sessions)** | **‑0.50 %** | The stock keeps falling after the stop; the loss is crystallised at the trough, not cut prematurely. |
| **Replacement‑minus‑sold (5 sessions)** | **‑0.28 %** | The new candidate on the same side under‑performs the exited stock, confirming the stop captured a losing trend. |
| **Tighter‑stop tests (X029 stop_atr = 2.5, X034 stop_atr = 2)** | **‑0.05 / ‑0.12 vs current, t ‑0.4 / ‑1.0** | Even a stop that is *tighter* than the current 3 ATR does not improve outcomes; it still exits near the bottom. |
| **Time‑limit exits (168 trades)** | **+5.59 %** exit, **+0.75 %** drift after 20 sessions | Winners are sold early, but the “left on the table” amount is modest and the replacement‑minus‑sold turns slightly negative (‑0.18 %). |
| **Rank‑faded exits (5017 trades)** | **+0.36 / +0.43 / +0.41** replacement‑minus‑sold at 5/10/20 sessions (t 4.6/4.1/3.1) | These exits work well; the problem is concentrated in the stop‑related group, not in time‑limit or “early” exits. |

**What the results teach about why exits go wrong**

1. **Stops hit the trough, not “too early.”** The stop‑reached group exits at ‑9.14 % while the best intra‑trade gain was only +1.58 %; the stock continues to fall after the exit. Widening the stop would only deepen the loss, not rescue the trade.  
2. **The stop distance (ATR) is too tight relative to the price move that triggers it.** Tighter‑stop experiments (lower ATR) perform worse, showing the current 3 ATR threshold already cuts losing trades at their nadir.  
3. **Rank‑faded exits are the only rule that consistently adds value.** They close when the ranking deteriorates, letting the replacement capture the next best opportunity; the stop‑related exits lack this systematic “fading” signal.  
4. **Time‑limit exits are a minor leak.** They only affect 168 trades and leave a modest amount of upside on the table; they are not the dominant source of exit error.  

**Proposed new rules (derived from the insight that stops are too tight and close at the worst point)**

{
  "rule": {
    "stop_atr": 4
  },
  "why": "Increasing the stop distance from 3 ATR to 4 ATR reduces the chance that a trade is stopped out at the trough of a losing trend, allowing more room for reversals and improving the replacement‑minus‑sold spread."
}

{
  "rule": {
    "confirm": 2
  },
  "why": "Requiring two consecutive evenings where the trade’s rank moves against the position before a stop or manual close is allowed prevents premature exits caused by short‑term adverse moves, ensuring that only genuine trend deteriorations trigger the exit."
}