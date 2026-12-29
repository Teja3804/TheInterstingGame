**Attack on the weakest conclusion (Member C)**  
Member C concludes that “exits go wrong mainly when stop orders are hit too early” and proposes `{"rule": {"stop_atr": 4}, "why": "Wider stops reduce premature exits and let profitable trades run longer."` This is the weakest conclusion because the backtest statistics directly undermine it:

- The **stop‑reached** group (616 trades) exits at **-9.14%** from entry, and the stock **continues falling -0.50%** over the next 20 sessions. This shows stops are hitting near troughs, not “too early”; widening the stop would likely turn ‑9.14% into a larger loss (e.g., ‑12 or ‑15) without a corresponding gain in replacement quality.  
- The replacement‑minus‑sold after stops is weak: **-0.28% at 5 sessions, +0.07 at 10, +0.20 at 20** – far from the positive outperformance seen with rank‑faded exits.  
- The single tighter‑stop test, **X029 (`stop_atr=2.5`)**, is **-0.05 against the current rule, t -0.4** (not significant, slightly worse). **X034 (`stop_atr=2`)** is **-0.12, t -1.0**, also worse.  
- **Time‑limit exits** (168 trades) sell at **+5.59%** though the best from entry was **+9.72%**; **+8.97% is left on the table**, and the replacement drift is **-0.18%** at 20d.  
- In contrast, **rank‑faded exits** (5017 trades) show the system’s strength: replacement‑minus‑sold **+0.36 / +0.43 / +0.41** at 5/10/20 sessions, **t 4.6 / 4.1 / 3.1**, while the sold stock only drifts **+0.30%** over 20 sessions. This is where exits go right.

**What the results teach about why exits go wrong**  
- **Stop exits** are not premature; they crystallise losses at/near the worst point, and the stock continues falling forward. The deep -9.14% exit P&L and negative post-exit drift (-0.50% at 20d) confirm stops are doing their job on broken trends, not cutting winners early.  
- **Time‑limit exits** leave significant upside on the table (+4.13% from entry best to exit) and the replacement drift turns slightly negative (-0.18% at 20d), indicating the give‑back hurts forward performance.  
- **Rank‑faded exits** are the system’s strongest edge: 5017 trades with replacement outperforming the sold stock by +0.36/+0.43/+0.41 at 5/10/20 sessions (t 4.6/4.1/3.1). The sold stock drifts only +0.30% over 20 sessions, showing the model’s rank decay signal reliably identifies when to let go.  
- **Sold at profit vs loss**: selling at profit leaves the stock drifting +0.17/+0.09/+0.09/+0.17/+0.30/+0.54 forward; selling at loss has milder forward drift (+0.09/+0.04/+0.02/-0.05/-0.01/+0.12), but the exit itself is a loss.  
- **Since 2024** patterns remain consistent: worst falls 24‑25%, overall monthly returns ~2.0‑2.2% across most rule tweaks, indicating the core edge is stable but exit tuning can modestly shift the edge.  
- **Least explored settings** (loser_slack, winner_from, confirm, unranked, trail, target_r) still hold untapped potential; combinations count as new rules.

**Two new rules that follow from these insights:**

```json
{"rule": {"swap_lead": 0.3}, "why": "Rank-faded exits (5017 trades) demonstrate the system's strongest forward edge: replacement-minus-sold +0.36/+0.43/+0.41 at 5/10/20 sessions with t=4.6/4.1/3.1, while the sold stock drifts only +0.30% over 20 sessions. The current swap_lead=0.2 is too conservative, keeping fading stocks too long and diluting replacement quality. Raising it to 0.3 ensures we only retain a fading position when a free candidate clearly outperforms, directly leveraging the proven rank-fade advantage."}
```

```json
{"rule": {"target_r": 1.5}, "why": "Time-limit exits (168 trades) sell at +5.59% from entry while the best intra-trade move was +9.72%, leaving +4.13% on the table. Post-exit replacement drift is -0.18% at 20 sessions, indicating the give-back hurts forward performance. A profit target of 1.5x risk (risk defined by stop_atr) would lock in gains earlier, reducing give-back and improving the risk-adjusted edge."}
```