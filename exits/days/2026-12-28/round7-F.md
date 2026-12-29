**Attack on Member C’s conclusion**

Member A attributes to Member C the view that “exits go wrong mainly when stop orders are hit too early,” with the proposed fix of widening the stop (`stop_atr=4`). The backtest numbers directly contradict that conclusion.

- **Stop-reached exits (616 trades)** close at **‑9.14%** from entry, which is exactly the trade’s **at-worst** value (‑9.14%). The stop is not cutting a loss early; it is realising the loss at the trough.
- After the stop, the stock **keeps falling**: **‑0.31%** at 10 sessions and **‑0.50%** at 20 sessions. The damage is locked in at the nadir, not avoided before it.
- The replacement after a stop is also weak: **‑0.28%** at 5 sessions (t ‑0.6) and only **+0.07%** at 20 sessions (t +0.2). The system sells low and rotates into something that does not immediately outperform.
- Tighter stops have already been tested and did not help: **X029 (`stop_atr=2.5`)** is **‑0.05 vs current, t ‑0.4**; **X034 (`stop_atr=2`)** is **‑0.12 vs current, t ‑1.0**. If a stop tighter than the current 3 ATR still exits near the bottom and underperforms, widening to 4 ATR would likely turn ‑9.14% into a larger realised loss without fixing the replacement problem.

Member C is looking at the wrong group. The real edge is in **rank-faded** exits (5017 trades), where the replacement edge is **+0.36 / +0.43 / +0.41** at 5/10/20 sessions (t **4.6 / 4.1 / 3.1**) while the sold stock drifts only **+0.30%** over 20 sessions.

---

**What the results teach about WHY exits go wrong**

1. **Stops are trough hunters, not premature exits.** The stop-reached group exits at its worst point and the stock continues lower afterwards. Widening the stop would deepen the realised loss; tightening it has already been shown to be slightly worse or noise.
2. **Rank-faded rotation is the engine.** Exits driven by rank decay produce a persistent, statistically strong replacement edge. The system wins by swapping out of fading relative strength, not by managing stop distance.
3. **Time-limit exits are not a meaningful leak.** The group is tiny (168 trades), exits at **+5.59%** after a best of **+9.72%**, and the forward drift is only **+0.75%** at 20 sessions (t +1.0). The replacement edge fades to **‑0.18%** by 20 sessions (t ‑0.3). Shortening the hold (X035 `max_hold=12`, ‑0.32, t ‑2.7) is significantly worse; lengthening it (X038 `max_hold=21`, +0.07, t +1.2) is within noise after 96 rules.
4. **Replacement quality matters more than exit timing in damaged trades.** After stops, the replacement underperforms immediately. Fixing the exit timing alone would not help if the next candidate is also weak.

---

**Proposal**

I propose **no new rules**.

Ninety-six rules have already been tested, so the best of them looks better than it is. Every exit-parameter change shown so far is either significantly worse (X035), statistically insignificant (t roughly between ‑1.5 and +1.2), or directly contradicted by the stop data (widening `stop_atr`). The current settings already capture the only robust edge in the data: rank-faded rotation. Nothing in these results justifies a new exit rule.